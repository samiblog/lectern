// 가운데의 객체 창들 (S2): 객체(와 함께 고른 것)마다 창 하나 — 탭으로 늘어선다. 머리(이름·보내기) · '보기' 단추(숫자 키 1~9) · '할 일' 단추 · 폼 · 결과.
// 창의 종류: object(파일 전체는 이름이 없는 것) · grid(값 격자 — 안은 grid.js) · start(새 작업 파일) · result(명령 줄에서 보기만 한 결과 — 파일마다 하나, 다음 결과로 바뀐다).
//
// - 파일을 고치는 것은 사람이 폼의 '실행'·할 일 단추를 누르거나 명령 줄에서 Enter 를 칠 때뿐이고, equion 이 자물쇠와 고친 차례로 쓴다.
//   화면이 본 고친 차례를 함께 보내, 그사이 터미널의 Claude 가 고쳤으면 아무것도 하지 않고 알린다 (conflict).
// - 고친 뒤에는 그 파일의 창을 모두 새 내용으로 — 보이는 창은 바로, 가려진 창은 볼 때 (w.dirty).
// - 무엇을 고르고 무엇을 할 수 있는지는 equion 이 보낸다. 여기는 화면 낱말로 그리기만 한다.

import { html, setHtml } from '/static/js/html.js';
import { S, emit } from '/static/js/store.js';
import { showMenu, menuGroups } from '/static/js/ui.js';
import { createDoc } from '/static/js/newdoc.js';
import { insertIntoDoc, editingDoc } from '/static/js/editor.js';
import { insertLines, linesEditable } from '/static/js/lineedit.js';
import { hereLine } from '/static/js/spotlight.js';
import { placeLine, placeText } from '/static/js/snippet.js';
import { askText } from '/static/js/putmenu.js';
import { aiName } from '/static/js/aitool.js';
import { $$, toast, copyText, basename, dirname, isMd, screenRect } from '/static/js/util.js';
import { showManual } from '/static/js/help.js';
import { showSpace } from '/static/js/spaces.js';
import { t } from '/static/js/i18n.js';
import { engineInfo, stateOf, call, loadCatalog, loadOutline, itemOf, askPrompt, filesNow, namesNow, lookAt } from './engine.js';
import { doing, stopDoing, drawWork, longNow } from './work.js';
import { joinNames, aliveNames, parseDo, demoteHeadings, madeName, worthWindow } from './data.js';
import { exhibitsIn, withSources, linksOf, bareView, namesIn, levelAt } from './sourcedata.js';
import { blockHtml, viewCount, drawMd, iconOf, doAttr } from './blocks.js';
import { formBox, runInfo, startContext, openForm, closeForm, focusForm, readForm, refreshForm, restyleForm, pickValue, onFormInput } from './forms.js';
import { part, save } from './frame.js';
import { drawFiles, markCurrent, prunePick, refreshList, toggleFile, setOpener } from './files.js';
import { attachLine, dropLine } from './cmdline.js';
import { drawOutput, refreshLog, noteOutput, dropLog, setShowAgain } from './output.js';
import { initUndo, drawUndo, undoFile } from './undo.js';
import { gridMarkup, drawGrid, gridDraft, gridAct, focusGrid, initGrid } from './grid.js';

const winsBox = () => /** @type {HTMLElement} */ (part('.st-windows'));
const alive = (w) => w.el.isConnected;
const q = (w, sel) => /** @type {any} */ (w.view.querySelector(sel));
const outlineOf = (w) => stateOf(w.tab).outlines.get(w.path);
const revisionOf = (w) => outlineOf(w)?.revision ?? null;
const shownNow = (w) => w.tab === S.tab && stateOf(w.tab).active === w && !part('.st-main').closest('[hidden]');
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
    <header class="st-win-head"><svg class="ficon" aria-hidden="true"><use href="#i-file"/></svg><h1 class="eq-title"></h1><span class="eq-stale" hidden>${t('낡음')}</span><span class="tb-spacer"></span>
      <button type="button" class="parts-send" data-act="send" title="${t('보이는 결과를 새 문서나 편집 중인 문서로 보냅니다 — 저장은 직접')}">${t('문서로 보내기…')}</button>
      <button type="button" class="parts-send" data-act="copy" title="${t('보이는 결과를 Markdown 으로 복사합니다')}">${t('복사')}</button></header>
    <div class="eq-notice" role="status" hidden></div>
    <div class="eq-before" hidden></div>
    <form class="eq-form" hidden autocomplete="off"></form>
    <div class="eq-after" hidden></div>
    <p class="eq-cmd" hidden></p>
    <div class="eq-out md-body"></div>
    <div class="eq-tail" hidden></div>
  </div>`);
  winsBox().append(el);
  return {
    id: ids, tab, kind, path, names, el, view: el.querySelector('.eq-view'), title: '',
    drawn: false, drawing: null, dirty: '', running: false, seq: 0, screen: null, shown: '', into: '', md: '',
    form: null, formSeq: 0, lastSent: '', values: {}, touched: false, runNote: '', liveTimer: 0,
  };
}

const findWin = (tab, kind, path, names = []) => stateOf(tab).wins.find((w) => w.kind === kind && w.path === path && joinNames(w.names) === joinNames(names));

/** 지금 창 오른쪽에 넣는다 */
function addWin(tab, w) {
  const st = stateOf(tab);
  const at = st.wins.indexOf(st.active);
  st.wins.splice(at < 0 ? st.wins.length : at + 1, 0, w);
  return w;
}

/** 창 하나를 앞으로. focus: 창에 초점 (명령 줄에서 온 것이면 초점은 줄에) */
export function activate(tab, w, { focus = true } = {}) {
  const st = stateOf(tab);
  st.active = w;
  if (tab !== S.tab) return Promise.resolve();
  showActive();
  save(tab);
  if (focus && w) focusWin(w);
  return w && (!w.drawn || w.dirty) ? draw(w) : Promise.resolve();
}

/** 창에 초점 — 값 격자는 칸들에 */
export function focusWin(w) {
  if (w.kind === 'grid' && w.grid) focusGrid(w);
  else w.el.focus({ preventScroll: true });
}

/** 지금 탭의 지금 창만 보이게 하고 둘레(탭 줄 · 맨 위 줄 · 목록의 강조 · 기록 · 명령 줄)를 맞춘다 */
export function showActive() {
  const st = S.tab ? stateOf(S.tab) : null;
  const w = st?.active || null;
  for (const el of winsBox().children) if (el.classList.contains('st-win')) /** @type {HTMLElement} */ (el).hidden = el !== w?.el;
  drawEmpty(!!st && !w);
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
    ? html`<p>${t('왼쪽에서 객체를 두 번 누르면 여기 창으로 열립니다.')}</p><p><button type="button" class="parts-send" data-act="new">${t('새 작업 파일')}</button></p>`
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
  const many = new Set(wins.filter((w) => w.path).map((w) => w.path)).size > 1;   // 파일이 여럿이면 어느 파일인지도
  const held = box.contains(document.activeElement);
  setHtml(box, wins.map((w) => html`<div class="st-tab${w === st.active ? ' active' : ''}${staleOf(w) ? ' stale' : ''}" data-win="${w.id}" title="${[w.path, w.names.join(' · '), staleOf(w) ? t('낡음 — 다시 하면 맞습니다') : '', gridDraft(w) ? t('저장하지 않은 칸 {n}개', { n: gridDraft(w) }) : ''].filter(Boolean).join('\n')}"><button type="button" role="tab" aria-selected="${w === st.active ? 'true' : 'false'}" aria-controls="${w.el.id}" tabindex="${w === st.active ? '0' : '-1'}"><svg class="ficon" aria-hidden="true"><use href="#${iconFor(w)}"/></svg><span>${titleOf(w)}${many && w.path && (w.names.length || w.kind === 'result') ? html`<small> ${basename(w.path).replace(/\.equion$/i, '')}</small>` : ''}</span>${gridDraft(w) ? html`<i class="st-unsaved" aria-label="${t('저장하지 않음')}">●</i>` : ''}</button><button type="button" class="st-tab-x" data-close tabindex="-1" title="${t('닫기 (Ctrl+W)')}" aria-label="${t('닫기')}">×</button></div>`));
  box.hidden = !wins.length;
  const tabEl = /** @type {HTMLElement | null} */ (box.querySelector('.st-tab.active'));
  tabEl?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  if (held) /** @type {HTMLElement | null} */ (tabEl?.querySelector('[role=tab]'))?.focus({ preventScroll: true });
}

/** 맨 위 줄 — 할 일 메뉴와 지금 파일의 상태 한 줄 */
function drawTop() {
  const st = S.tab ? stateOf(S.tab) : null;
  const w = st?.active;
  const o = w?.path ? st.outlines.get(w.path) : null;
  const say = part('.st-state');
  say.textContent = o?.head || w?.path || '';
  say.title = o?.head || '';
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
  if (st.active === w) st.active = null;
  save(w.tab);
  if (w.tab !== S.tab) { st.active ??= st.wins[Math.min(i, st.wins.length - 1)] || null; return; }
  if (st.active) drawTabs();
  else if (st.wins.length) activate(w.tab, st.wins[Math.min(i, st.wins.length - 1)], { focus });
  else showActive();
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
 * @param {{act?: any, focus?: boolean}} [options] act: 연 뒤에 할 일 — 화면 자료의 명령
 */
export async function openWin(tab, path, names = [], { act = null, focus = true } = {}) {
  if (Array.isArray(act?.grid)) return openGrid(tab, path, act.grid, { focus });
  return showWin(tab, 'object', path, names, { act, focus });
}

/** 값 격자의 창 (S6) — names 가 비면 파일의 시리즈 모두 */
export const openGrid = (tab, path, names = [], { focus = true } = {}) => showWin(tab, 'grid', path, names.filter((n) => typeof n === 'string'), { focus });

async function showWin(tab, kind, path, names, { act = null, focus = true } = {}) {
  let w = findWin(tab, kind, path, names);
  if (!w) w = addWin(tab, makeWin(tab, kind, path, names));
  toggleFile(tab, path, true);
  const drawn = activate(tab, w, { focus });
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
    if (!findWin(tab, kind, v.path, v.names)) st.wins.push(makeWin(tab, kind, v.path, v.names));
  }
  st.active = st.wins[tab.ext?.active || 0] || st.wins[0] || null;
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
  const items = top.flatMap((b) => (b.type === 'buttons' ? b.items || [] : []));
  const first = items.find((x) => x.into === 'view' && x.primary) || items.find((x) => x.into === 'view');
  let n = 0;
  for (const [sel, list] of /** @type {[string, any[]][]} */ ([['.eq-before', top], ['.eq-tail', tail]])) {
    const box = q(w, sel);
    setHtml(box, list.map((b) => { const markup = blockHtml(b, true, n); n += viewCount(b); return markup; }));
    box.hidden = !list.length;
  }
  drawHead(w);
  const pressed = view === 'again' && w.into !== first?.id ? items.find((x) => x.id === w.into && x.into === 'view') : null;
  if (pressed) await runInto(w, pressed.id, pressed.do, { quiet: true });
  else if (view && seq === w.seq) {
    w.into = first?.id || '';
    w.shown = viewKey(names);
    await drawOut(w, at < 0 ? '' : String(blocks[at].md || ''), '');
  }
  markInto(w);
}

function drawHead(w) {
  w.title = (w.kind === 'object' && w.names.length <= 1 && w.screen?.title) || titleOf(w);
  q(w, '.eq-title').textContent = w.title;
  q(w, '.st-win-head use').setAttribute('href', `#${iconFor(w)}`);
  if (w.kind === 'grid') return;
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
}

/** 결과 md 를 결과 자리에. typed: 명령 줄에서 친 글, command: 터미널에서 같은 일을 하는 명령, view: 같은 표를 다시 보는 명령 (고친 명령의 결과에 equion 이 준다 — est → show, solve → solution) */
async function drawOut(w, md, command, typed = '', view = '') {
  w.md = md;
  w.seeing = view;   // 보낼 때 이을 보기 — 고친 명령의 결과면 equion 이 준 것
  w.command = command || '';   // 보낼 때 다시 볼 명령을 찾는 데 (S5)
  w.rev = revisionOf(w);
  const cmd = q(w, '.eq-cmd');
  cmd.hidden = !command && !typed;
  if (!cmd.hidden) setHtml(cmd, [typed ? html`<span class="eq-typed"><b>›</b> <code>${typed}</code></span>` : '', command ? html`${t('같은 일을 터미널에서:')} <code>equion ${w.path} ${command}</code>` : '']);
  notice(w, '');
  q(w, '.eq-out').classList.toggle('own', w.shown.startsWith('view:'));
  await drawMd(q(w, '.eq-out'), md, { tab: w.tab, path: w.path });
}

/** 결과가 창 아래로 밀려 있으면(폼·단추가 길 때) 보이게 올린다 */
function showOut(w) {
  const cmd = q(w, '.eq-cmd');
  const el = cmd.hidden ? q(w, '.eq-out') : cmd;
  const bar = q(w, '.st-win-head').offsetHeight;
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
  const w = stateOf(tab).active;
  if (w?.dirty && w.drawn && !w.running) await draw(w);
}

/** 고친 뒤 — 객체 목록과 창들을 새 내용으로 */
async function applied(tab, path, skip = null, from = 'own') {
  await loadOutline(tab, path);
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
  await drawOut(w, r.md || '', r.command, typed, r.view || '');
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
  activate(tab, w, { focus: false });
  return w;
}

/** '보기' 단추 — 결과 자리만 바꾼다 (파일은 바꾸지 않으니 고친 차례를 보내지 않는다) */
async function runInto(w, id, cmd, { quiet = false } = {}) {
  const { names } = w;
  w.seq += 1;
  const { seq } = w;
  try {
    const label = (w.screen?.blocks || []).flatMap((b) => (b.type === 'buttons' ? b.items || [] : [])).find((x) => x.id === id)?.label || cmd.run;
    const r = await doing(w.tab, { key: w, label: `${titleOf(w)} — ${label}` }, (work) => call(w.tab, 'run', { path: w.path, action: cmd.run, values: cmd.values || {} }, work));
    if (!alive(w) || seq !== w.seq) return;   // 그사이 다른 것을 눌렀다
    w.into = id;
    w.shown = viewKey(names);
    if (!quiet) noteOutput(w.tab, w.path, { cmd: r.command || cmd.run, summary: r.summary || r.title || '', md: r.md || '', changed: !!r.changed });
    await drawOut(w, r.md, r.command);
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

// ---- 결과 보내기 ------------------------------------------------------------------------

/**
 * 보이는 결과가 나오는 보기 명령들 — 이 결과의 명령부터, 다음은 그 객체의 다른 보기. own: 첫 것이 바로 이 결과다.
 * 파일을 고친 명령(추정·풀이)의 결과도 '보기' 에 같은 표가 있으면 이을 수 있다
 */
async function viewsOf(w) {
  const seen = w.seeing || bareView(w.command);
  if (w.kind !== 'object') return { views: [seen].filter(Boolean), own: true };
  const { items = [] } = await call(w.tab, 'verbs', { path: w.path, names: w.names });
  const verbs = items.filter((x) => x.changes === false && x.command && x.do?.run).map((x) => ({ id: x.id, view: bareView(x.command) }));
  const now = verbs.find((x) => x.id === w.into)?.view;
  const first = seen || now || '';
  return { views: [...new Set([first, ...verbs.map((x) => x.view)])].filter(Boolean).slice(0, 8), own: !!first };
}

/** 보낼 표·차트의 출처 (S5) — 자료 줄의 글, 다시 볼 명령, 고친 차례. 볼 수 없으면 글만 */
async function sourceOf(w) {
  const { tab, path, md } = w;
  let rev = w.rev ?? 0;
  /** @type {({view: string, item: number} | null)[]} */
  let links = [];
  let names = w.names;
  try {
    const file = (await filesNow(tab)).find((f) => f.path === path);
    if (file) {
      const { views, own } = await viewsOf(w);
      const looks = [];
      let mine = own;
      for (const view of views) {
        const now = await lookAt(tab, file, view).catch(() => null);
        if (now) looks.push({ view, now });
        else if (view === views[0]) mine = false;   // 이 결과의 명령은 보기가 아니다 (est · solve)
        links = linksOf(md, looks, mine);
        if (links.every(Boolean)) break;
      }
      if (linksOf(md, looks).every(Boolean)) rev = file.revision ?? rev;
      if (w.kind !== 'object' && w.command) names = namesIn(bareView(w.command), await namesNow(tab, file));
    }
  } catch { /* 이을 수 없으면 자료 글만 */ }
  const what = [basename(path), names.length > 3 ? t('{names} 외 {n}', { names: names.slice(0, 2).join(' · '), n: names.length - 2 }) : names.join(' · ')].filter(Boolean).join(' · ');
  return { text: rev ? t('자료: {what} · 고친 차례 {n}', { what, n: rev }) : t('자료: {what}', { what }), path, rev, links };
}

/**
 * 결과를 문서로 보낸다 (S2·S5) — 표·차트마다 바로 아래에 자료 줄. 보고 있는 문서의 현재 줄 아래(바로 저장, Ctrl+Z 로 되돌림),
 * 편집 중인 문서의 커서 자리, 새 문서로. 표·차트가 여럿이면 하나만 보낼 수도 있다
 */
function sendOut(w, button) {
  if (!w.md) return;
  const { md } = w;
  const list = exhibitsIn(md.replace(/\r\n?/g, '\n').split('\n'));
  const lines = md.split('\n');
  const pane = S.pane;
  const editing = editingDoc();
  const reading = !editing && pane?.current?.type === 'doc' && isMd(pane.current.path || '') && linesEditable() ? pane.current.path : '';
  const here = reading ? hereLine() : 0;

  /** only 번째 표·차트(-1 은 전부)를 넣을 글 — level: 결과의 제목이 될 단계 */
  const ready = async (only) => {
    const from = await sourceOf(w);
    const lost = (only < 0 ? from.links.slice(0, list.length) : [from.links[only]]).filter((x) => !x).length + (from.links.length ? 0 : only < 0 ? list.length : 0);
    return { body: (level) => withSources(only < 0 ? demoteHeadings(md, level) : md, from, only),
      note: list.length && lost ? ` · ${t('{n}개는 다시 볼 보기가 없어 자료 글만 달았습니다', { n: lost })}` : '' };
  };
  const toNew = async (only) => {
    const guess = `${dirname(w.path) ? `${dirname(w.path)}/` : ''}${basename(w.path).replace(/\.equion$/i, '')}-${t('결과')}.md`;
    const where = await askText({ title: t('새 문서의 경로 — 같은 이름이 있으면 만들지 않습니다'), value: guess });
    if (!where) return;
    const { body, note } = await ready(only);
    const made = await createDoc(where.trim(), { title: outlineOf(w)?.title || basename(w.path) });
    showSpace('doc', { focus: false });   // 저장은 사람이 하니 문서가 보이게 (나란히면 그대로)
    const piece = body(2);
    await insertIntoDoc(made, (text) => ({ line: text.split('\n').length, ch: 0, text: `\n${piece}\n`, offset: 1, size: piece.length }));
    toast(t('새 문서에 넣었습니다 — Ctrl+S 로 저장합니다') + note);
  };
  const toCursor = async (only) => {
    const { body, note } = await ready(only);
    showSpace('doc', { focus: false });
    await insertIntoDoc(editing.path, (text, ed) => {
      const cur = ed.cm.getCursor();
      const piece = body(levelAt(text.split('\n'), cur.line + 1));
      return { line: cur.line, ch: cur.ch, text: `\n${piece}\n`, offset: 1, size: piece.length };
    });
    if (note) toast(note.slice(3));
  };
  const toHere = async (only) => {
    const { body, note } = await ready(only);
    showSpace('doc', { focus: false });
    if (S.pane !== pane || pane.current?.path !== reading) return;
    const ok = await insertLines(pane, reading, (text) => {
      const all = text.split('\n');
      const inside = exhibitsIn(all).find((x) => (x.caption < 0 ? x.a : x.caption) <= here - 1 && here - 1 <= x.end);   // 표의 캡션이나 자료 줄이면 그 표 다음에
      const at = placeLine(text, here ? { at: 'cursor', line: inside ? inside.end : here - 1 } : { at: 'end' });
      return placeText(all, at, body(levelAt(all, at)));
    });
    if (ok) toast(t('{name} 에 넣었습니다 — Ctrl+Z 로 되돌립니다', { name: basename(reading) }) + note, '', 5000);
  };
  const guard = (fn, only) => () => fn(only).catch((e) => toast(e.message, 'error'));
  /** @returns {MenuItem[]} */
  const places = (only) => [
    ...(reading ? [{ label: t('보고 있는 문서의 현재 줄 아래에 — {name}', { name: basename(reading) }), action: guard(toHere, only) }] : []),
    ...(editing ? [{ label: t('편집 중인 문서의 커서 자리로 — {name}', { name: basename(editing.path) }), action: guard(toCursor, only) }] : []),
    { label: t('새 문서로…'), action: guard(toNew, only) },
  ];
  const r = screenRect(button);
  showMenu(r.left, r.bottom + 2, [...places(-1), ...(list.length > 1 ? /** @type {MenuItem[]} */ (['-', { header: t('하나만 보내기') },
    ...list.slice(0, 20).map((x, i) => ({ label: x.caption < 0 ? (x.kind === 'chart' ? t('차트') : t('표')) : lines[x.caption].trim().replace(/\*\*/g, ''), sub: () => places(i) }))]) : [])]);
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
  initGrid({ saved: gridSaved, notice, open: (tab, path, names) => openWin(tab, path, names), tabs: () => { if (S.tab) drawTabs(); }, renamed: (w) => { drawHead(w); if (S.tab) drawTabs(); save(w.tab); } });
  initUndo({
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
  const box = winsBox();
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
  part('.st-groups').addEventListener('click', (e) => {
    const b = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.eq-group'));
    if (b) groupMenu(b);
  });
  const tabs = part('.st-tabs');
  const tabAt = (e) => { const id = Number(/** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.st-tab'))?.dataset.win); return S.tab ? stateOf(S.tab).wins.find((w) => w.id === id) : null; };
  tabs.addEventListener('click', (e) => {
    const w = tabAt(e);
    if (!w) return;
    if (/** @type {HTMLElement} */ (e.target).closest('[data-close]')) closeWin(w);
    else activate(S.tab, w);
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

/** 문서 스타일·색 조합이 바뀌었다 — 보이는 결과의 차트를 새 색으로 (가려진 창은 볼 때) */
export function restyle() {
  if (!S.tab) return;
  for (const w of stateOf(S.tab).wins) {
    if (w.md) drawMd(q(w, '.eq-out'), w.md, { tab: w.tab, path: w.path });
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
