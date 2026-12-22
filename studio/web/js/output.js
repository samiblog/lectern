// 아래의 출력 기록 (S2): 지금 작업 파일에 한 일이 명령 한 줄씩 — 언제 · 누가(사람 · 터미널 · Claude) · 무엇을 · 결과 한 줄. 새것이 맨 아래.
// 파일을 고친 일은 equion 이 파일에 남긴 '한 일'(history) 그대로이고, 보기만 한 명령과 틀린 줄은 이 창을 켜 둔 동안만 남는다.
// 누르면 명령 줄에 넣고, 두 번 누르면 다시 한다. '결과'는 그때 나온 표와 그림을 다시 본다 (이번에 켠 뒤의 것만).

import { html, setHtml } from '/static/js/html.js';
import { S } from '/static/js/store.js';
import { showMenu, menuGroups } from '/static/js/ui.js';
import { toast, copyText, screenRect } from '/static/js/util.js';
import { t } from '/static/js/i18n.js';
import { stateOf, call } from './engine.js';
import { mergeLog, scriptOf, undoKey } from './data.js';
import { part, toggleOutput } from './frame.js';
import { useCommand, runCommand, whoName } from './cmdline.js';
import { undoFile } from './undo.js';

const LIMIT = 200;
/** 그때의 결과를 다시 보이는 함수 (windows.js) */
let showAgain = (/** @type {any} */ _tab, /** @type {string} */ _path, /** @type {any} */ _entry) => {};
export const setShowAgain = (fn) => { showAgain = fn; };

/** 그 파일의 기록: past 는 파일에 남은 것(history — 새것 먼저), mine 은 이번에 켠 뒤 여기서 한 것 (오래된 것 먼저) */
function logOf(tab, path) {
  const { logs } = stateOf(tab);
  if (!logs.has(path)) logs.set(path, { past: null, mine: [] });
  return logs.get(path);
}

const two = (n) => String(n).padStart(2, '0');
function when(at) {
  const d = new Date(at);
  if (Number.isNaN(d.getTime())) return '';
  const clock = `${two(d.getHours())}:${two(d.getMinutes())}`;
  return d.toDateString() === new Date().toDateString() ? clock : `${two(d.getMonth() + 1)}-${two(d.getDate())} ${clock}`;
}

let entries = [];   // 지금 그린 기록 (오래된 것 먼저)

/** 지금 창의 파일의 기록을 그린다. 맨 아래를 보고 있었으면 맨 아래로 */
export function drawOutput() {
  const box = part('.st-output');
  if (!box) return;
  const tab = S.tab;
  const path = tab ? stateOf(tab).active?.path || '' : '';
  box.hidden = !path;
  part('.st-out-resizer').hidden = !path;
  if (!path) { entries = []; setHtml(box, ''); return; }
  const log = logOf(tab, path);
  entries = mergeLog(log.past, log.mine);
  const list = box.querySelector('.st-log');
  const down = !list || list.scrollHeight - list.scrollTop - list.clientHeight < 24 || box.dataset.path !== path;
  box.dataset.path = path;
  const off = stateOf(tab).layout.outputOff;
  setHtml(box, [html`<div class="st-out-head"><button type="button" class="st-out-fold" data-out="fold" aria-expanded="${off ? 'false' : 'true'}" title="${off ? t('출력 기록 펼치기') : t('출력 기록 접기')}"><span class="caret${off ? '' : ' open'}" aria-hidden="true"></span>${t('출력 기록')}</button><span class="st-out-info">${path} · ${log.past ? t('{n}줄', { n: entries.length }) : t('읽는 중…')}</span><span class="tb-spacer"></span><button type="button" class="text-btn" data-out="script" title="${t('파일을 고친 명령만 처음부터 차례대로 복사합니다 — 같은 일을 다시 할 때')}">${t('명령 모두 복사')}</button></div>`,
    html`<div class="st-log" tabindex="-1">${entries.length ? entries.map((x, i) => html`<div class="st-log-row${x.error ? ' bad' : ''}${x.changed ? '' : ' view'}${x.undone ? ' undone' : ''}" data-i="${i}" title="${[x.cmd, x.error || x.summary].filter(Boolean).join('\n')}"><span class="st-log-at">${when(x.at)}</span><span class="st-log-who${x.who === 'claude' ? ' ai' : ''}">${whoName(x.who)}</span><code>${x.cmd}</code><span class="st-log-sum">${x.error || x.summary || ''}</span>${x.md ? html`<button type="button" class="text-btn" data-out="again" title="${t('그때 나온 결과를 다시 봅니다')}">${t('결과')}</button>` : ''}</div>`)
      : log.past ? html`<p class="eq-empty">${t('아직 한 일이 없습니다 — 메뉴에서 고르거나 아래 명령 줄에 치면 여기 한 줄씩 남습니다')}</p>` : ''}</div>`]);
  if (down) { const l = box.querySelector('.st-log'); l.scrollTop = l.scrollHeight; }
}

/** 파일에 남은 한 일을 다시 읽는다 */
export async function refreshLog(tab, path) {
  if (!path) return;
  const log = logOf(tab, path);
  try {
    log.past = (await call(tab, 'history', { path, limit: LIMIT })).items || [];
  } catch { /* 읽지 못했으면 앞의 것 그대로 */ }
  if (tab === S.tab && stateOf(tab).active?.path === path) drawOutput();
}

/** 여기서 한 일을 적는다 — entry: {cmd, typed?, summary?, md?, changed, error?}. 고친 일은 파일의 기록을 다시 읽어 그 줄에 결과를 붙인다 */
export async function noteOutput(tab, path, entry) {
  const log = logOf(tab, path);
  log.mine.push({ who: 'lectern', at: new Date().toISOString(), ...entry });
  if (log.mine.length > LIMIT) log.mine.shift();
  if (entry.changed) await refreshLog(tab, path);
  else drawOutput();
}

export const dropLog = (tab, path) => { stateOf(tab).logs.delete(path); };

function copyScript() {
  const text = scriptOf(entries);
  if (!text) { toast(t('파일을 고친 명령이 없습니다')); return; }
  copyText(text).then(() => toast(t('명령 {n}줄을 복사했습니다', { n: text.split('\n').length })));
}

function rowMenu(x, y, entry) {
  const tab = S.tab;
  const { path } = stateOf(tab).active;
  const o = tab.readonly ? null : stateOf(tab).outlines.get(path);
  const same = (/** @type {any} */ item) => !!item && entry.changed && undoKey(item) === undoKey(entry);
  showMenu(x, y, menuGroups([
    { label: t('명령 줄에 넣기'), hint: t('누르기'), action: () => useCommand(entry.typed || entry.cmd) },
    { label: t('다시 하기'), hint: t('두 번 누르기'), action: () => runCommand(entry.typed || entry.cmd) },
    ...(entry.md ? [{ label: t('그때의 결과 보기'), action: () => showAgain(tab, path, entry) }] : []),
    ...(same(o?.undo) ? [{ label: t('이 일 되돌리기'), hint: 'Ctrl+Z', action: () => undoFile() }] : []),
    ...(same(o?.redo) ? [{ label: t('되돌린 것 다시 하기'), hint: 'Ctrl+Y', action: () => undoFile(false) }] : []),
  ], [{ label: t('명령 복사'), action: () => copyText(entry.cmd) }, { label: t('명령 모두 복사'), action: copyScript }]));
}

export function initOutput() {
  const box = part('.st-output');
  const at = (e) => entries[Number(/** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.st-log-row'))?.dataset.i ?? -1)];
  box.addEventListener('click', (e) => {
    const act = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('[data-out]'))?.dataset.out;
    if (act === 'fold') { toggleOutput(); drawOutput(); return; }
    if (act === 'script') { copyScript(); return; }
    const entry = at(e);
    if (!entry || !window.getSelection()?.isCollapsed) return;   // 글을 끌어 고른 것
    if (act === 'again') showAgain(S.tab, stateOf(S.tab).active.path, entry);
    else if (e.detail < 2) useCommand(entry.typed || entry.cmd);
  });
  box.addEventListener('dblclick', (e) => {
    const entry = at(e);
    if (entry && !/** @type {HTMLElement} */ (e.target).closest('[data-out]')) runCommand(entry.typed || entry.cmd);
  });
  box.addEventListener('contextmenu', (e) => {
    const entry = at(e);
    if (!entry) return;
    e.preventDefault();
    rowMenu(e.clientX, e.clientY, entry);
  });
  box.addEventListener('keydown', (e) => {   // F6 으로 왔을 때 — ↑·↓ 로 줄을 옮기고 Enter 로 넣는다
    const rows = [...box.querySelectorAll('.st-log-row')];
    if (!rows.length || e.ctrlKey || e.altKey || e.metaKey) return;
    let i = rows.findIndex((r) => r.classList.contains('on'));
    if (e.key === 'ArrowUp') i = i < 0 ? rows.length - 1 : Math.max(0, i - 1);
    else if (e.key === 'ArrowDown') i = i < 0 ? rows.length - 1 : Math.min(rows.length - 1, i + 1);
    else if (e.key === 'Enter' && i >= 0) { useCommand(entries[i].typed || entries[i].cmd); e.preventDefault(); return; }
    else if ((e.key === 'ContextMenu' || (e.key === 'F10' && e.shiftKey)) && i >= 0) {
      const r = screenRect(/** @type {HTMLElement} */ (rows[i]));
      rowMenu(r.left + 60, r.bottom, entries[i]);
      e.preventDefault();
      e.stopPropagation();
      return;
    } else return;
    rows.forEach((r, j) => r.classList.toggle('on', j === i));
    rows[i].scrollIntoView({ block: 'nearest' });
    e.preventDefault();
    e.stopPropagation();
  });
}
