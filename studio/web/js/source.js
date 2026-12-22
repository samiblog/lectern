// 보고서의 표·차트와 분석을 잇는다 (S5): 이어진 것(sourcedata.js 의 주석)의 표시 · 낡음 · 다시 보내기 · 분석에서 열기.
//
// - 보고서는 몰래 바뀌지 않는다. 열 때와 작업 파일이 바뀔 때 출처의 보기를 다시 보고(읽기만) 자료 줄 끝에 표시(.st-src — 글자 없이 CSS 로만 그려
//   복사·선택에 섞이지 않는다)를 달 뿐이고, 문서를 고치는 것은 사람이 '다시 보내기' 를 고를 때 그 표·차트만이다 — 코어의 저장 길(replaceLines)로, 되돌리기 한 걸음.
// - 이어진 것이 없는 문서에서는 아무것도 묻지 않는다 (작업 프로세스를 띄우지 않는다). 편집 모드에서는 표시하지 않는다.
// - 결과물(인쇄·PDF·html)에서는 코어가 lec-ext-mark 를 걷는다. Lectern 판에서는 자료 줄의 글만 보인다.

import { S, on } from '/static/js/store.js';
import { showMenu } from '/static/js/ui.js';
import { addDocItems, addExportNote } from '/static/js/ext.js';
import { replaceLines, linesEditable, lineEditing } from '/static/js/lineedit.js';
import { followLine } from '/static/js/spotlight.js';
import { showSpace } from '/static/js/spaces.js';
import { solo } from '/static/js/solo.js';
import { $$, basename, debounce, screenRect, toast } from '/static/js/util.js';
import { t } from '/static/js/i18n.js';
import { engineInfo, stateOf, filesNow, lookAt, namesNow } from './engine.js';
import { hasMarks, sourcesIn, findFile, namesIn, judge, edited, cellsChanged, renewAll, unlink, oldNumbers, oldIn, swapOld, placeOf } from './sourcedata.js';
import { openView } from './windows.js';

const BUSY_WAIT = 4000;   // 분석이 다른 계산을 하는 중이면 이만큼 뒤에 다시 묻는다
const BUSY_TRIES = 8;

/** 나쁜 것부터 — 목록의 차례 */
const ORDER = ['changed', 'stale', 'gone', 'wait', 'ok'];
const STATE = () => ({
  changed: t('낡음 — 분석의 값이 바뀌었습니다'),
  stale: t('낡음 — 분석에서 다시 계산해야 합니다'),
  gone: t('출처를 찾지 못했습니다'),
  wait: t('아직 견주지 못했습니다'),
  ok: t('분석과 같습니다'),
});
const LABEL = () => ({ changed: t('낡음 — 다시 보내기…'), stale: t('낡음 — 다시 계산…'), gone: t('출처 없음') });

/** @type {HTMLButtonElement | null} */
let button = null;

const docPath = (pane) => (pane?.view && !pane.editor && pane.view.classList.contains('md-body') && !pane.view.classList.contains('code-view') ? pane.view.dataset.docPath || '' : '');
const sourcesOf = (pane) => (pane?.sources && pane.sources.path === docPath(pane) ? pane.sources.list : []);

// ---- 견주기 ---------------------------------------------------------------------------

/** 출처 하나를 지금 분석과 견준다 — {file, state, note, now} */
async function stateNow(tab, files, src) {
  const path = findFile(src.path, files.map((f) => f.path));
  const file = files.find((f) => f.path === path);
  if (!file) return { file: null, state: 'gone', note: t('작업 파일이 없습니다: {path}', { path: src.path }) };
  try {
    const now = await lookAt(tab, file, src.view);
    const names = await namesNow(tab, file);
    const old = namesIn(src.view, names).filter((n) => names.get(n));
    const state = judge(src, { ...now, stale: old.length > 0 });
    const note = state === 'stale' ? t('{names} — 추정·풀이 뒤에 식이나 자료가 바뀌었습니다', { names: old.join(', ') })
      : state === 'gone' ? t("보기 '{view}' 에 이 표·차트가 이제 없습니다", { view: src.view }) : '';
    return { file, state, note, now };
  } catch (e) {
    const err = /** @type {any} */ (e);
    return { file, state: /^(input|missing|denied)$/.test(err.kind) ? 'gone' : 'wait', note: err.message, busy: err.kind === 'busy' };
  }
}

/** 문서를 그린 뒤, 작업 파일이 바뀐 뒤 — 이어진 것마다. 그사이 다시 그렸으면 앞의 것은 버린다 */
async function check(pane, tries = 0) {
  const gen = (pane.sourceGen = (pane.sourceGen || 0) + 1);
  const path = docPath(pane);
  const lines = pane.source?.path === path ? pane.source.lines : null;
  const found = path && lines && hasMarks(lines) ? sourcesIn(lines) : [];
  if (!found.length) {
    pane.sources = null;
    clear(pane);
    if (pane === S.pane) renderStatus();
    return;
  }
  let list;
  if (!engineInfo().ready) list = found.map((s) => ({ ...s, file: null, state: 'wait', note: engineInfo().problem || '' }));
  else {
    try {
      const files = await filesNow(pane.tab);
      list = [];
      for (const s of found) list.push({ ...s, ...await stateNow(pane.tab, files, s) });   // 차례로 — 작업 프로세스는 하나다
    } catch (e) {
      const err = /** @type {any} */ (e);
      list = found.map((s) => ({ ...s, file: null, state: 'wait', note: err.message, busy: err.kind === 'busy' }));
    }
  }
  if (gen !== pane.sourceGen || docPath(pane) !== path || pane.source.lines !== lines) return;
  pane.sources = { path, list };
  paint(pane);
  if (pane === S.pane) renderStatus();
  if (tries < BUSY_TRIES && list.some((s) => s.busy)) setTimeout(() => { if (gen === pane.sourceGen) check(pane, tries + 1); }, BUSY_WAIT);
}

const panesOf = (tab) => (tab?.panes || []).filter((p) => p.sources);
const recheck = debounce(() => { for (const p of panesOf(S.tab)) check(p); }, 300);

// ---- 표시 ----------------------------------------------------------------------------

function clear(pane) {
  for (const el of $$('.st-src', pane.view)) el.remove();
}

/** 무엇이 달라졌는지 한 줄 — '칸 3개: dlog(Y) · 추정값 0.9067 → 0.9312, …' */
function diffText(pane, s) {
  if (s.state !== 'changed') return '';
  const { cells, shape } = cellsChanged(pane.source.lines, s, s.now) || { cells: [], shape: true };
  const grew = s.kind === 'chart' ? t('차트의 자료가 바뀌었습니다') : shape ? t('표의 행이나 열이 바뀌었습니다') : '';
  if (!cells.length) return grew || t('캡션이 바뀌었습니다: {title}', { title: s.now.list[placeOf(s, s.now)].title });
  const some = cells.slice(0, 3).map((c) => `${c.at} ${c.was || '…'} → ${c.now || '…'}`.trim()).join(', ');
  return [grew, cells.length > 3 ? t('칸 {n}개: {some} …', { n: cells.length, some }) : t('칸 {n}개: {some}', { n: cells.length, some })].filter(Boolean).join(' · ');
}

const nameOf = (s) => s.title || (s.kind === 'chart' ? t('차트') : t('표'));
const tipOf = (pane, s) => [STATE()[s.state], s.note, diffText(pane, s), s.state !== 'ok' && edited(s) ? t('보낸 뒤 문서에서 손으로 고친 값이 있습니다') : '',
  `${s.file?.path || s.path} · ${s.view}`].filter(Boolean).join('\n');

function paint(pane) {
  clear(pane);
  const label = LABEL();
  const rows = $$('p[data-lines]', pane.view);
  for (const s of sourcesOf(pane)) {
    const p = rows.find((el) => { const [a, b] = el.dataset.lines.split('-').map(Number); return a <= s.line && s.line <= (b || a); });
    if (!p) continue;
    const mark = document.createElement('span');
    mark.className = `lec-ext-mark st-src src-${s.state}`;
    mark.dataset.line = String(s.line);
    mark.dataset.label = label[s.state] || '';
    mark.title = tipOf(pane, s);
    mark.setAttribute('role', 'button');
    mark.setAttribute('aria-label', mark.dataset.label || STATE()[s.state]);
    mark.setAttribute('contenteditable', 'false');
    p.append(mark);
  }
}

/** 다시 보낸 뒤 글에 남은 옛 값 — 다시 보낼 때 달라진 칸의 옛 값을 문서마다 기억해 두고(이번 실행 동안) 지금 글에서 찾는다 */
const leftIn = (pane, lines = pane.source.lines) => oldIn(lines, stateOf(pane.tab).leftover?.get(docPath(pane)) || []);

function renderStatus() {
  if (!button) return;
  const list = sourcesOf(S.pane);
  button.hidden = !list.length;
  if (!list.length) return;
  const old = list.filter((s) => s.state === 'changed' || s.state === 'stale').length;
  const gone = list.filter((s) => s.state === 'gone').length;
  const left = leftIn(S.pane).length;
  button.classList.toggle('warn', old + gone + left > 0);
  button.querySelector('span').textContent = (old ? t('낡은 표·차트 {m}/{n}', { m: old, n: list.length }) : gone ? t('출처 없음 {m}/{n}', { m: gone, n: list.length }) : t('분석 출처 {n}', { n: list.length })) + (left ? ` · ${t('글에 옛 값 {n}', { n: left })}` : '');
  button.title = t('분석에서 보낸 표·차트 {n} — 낡은 것 {m}. 누르면 목록', { n: list.length, m: old });
}

// ---- 하기 ----------------------------------------------------------------------------

const canEdit = (pane) => S.pane === pane && linesEditable() && !lineEditing();
const waiting = (pane) => sourcesOf(pane).filter((s) => s.state === 'changed');

/** 고른 표·차트를 지금 값으로. force: 손으로 고친 것도 */
async function resend(pane, picks, force = false) {
  const { tab } = pane;
  if (!canEdit(pane)) { toast(t('지금은 이 문서를 고칠 수 없습니다 — 고치던 줄을 마친 뒤 다시 하세요')); return; }
  const { lines } = pane.source;
  const path = docPath(pane);
  const mine = force ? [] : picks.filter((s) => edited(s));
  const plan = [];
  try {
    const files = await filesNow(tab);
    for (const src of picks.filter((s) => !mine.includes(s))) {
      const r = await stateNow(tab, files, src);
      if (r.now && r.file && r.state !== 'gone') plan.push({ src: { ...src, path: r.file.path }, now: r.now, rev: r.file.revision || 0 });
    }
  } catch (e) {
    toast(/** @type {any} */ (e).message, 'error');
    return;
  }
  if (!canEdit(pane) || pane.source.lines !== lines) return;   // 묻는 사이 문서가 바뀌었다 — 새로 견준 표시가 곧 나온다
  const left = mine.length ? ` · ${t('손으로 고친 {n}개는 두었습니다 — 하나씩 고르세요', { n: mine.length })}` : '';
  if (!plan.length) {
    if (left) toast(left.slice(3));
    else check(pane);
    return;
  }
  const { start, before, after } = renewAll(lines, plan);
  const nums = oldNumbers(plan.flatMap((x) => cellsChanged(lines, x.src, x.now)?.cells || []));
  const leftover = (stateOf(tab).leftover ??= new Map());
  leftover.set(path, [...(leftover.get(path) || []), ...nums].slice(-400));
  try {
    if (!await replaceLines(pane, path, start, before, after)) { toast(t('다른 곳에서 문서가 바뀌어 하지 않았습니다 — F5 를 누르면 다시 불러옵니다'), 'error'); return; }
    const found = leftIn(pane, [...lines.slice(0, start - 1), ...after, ...lines.slice(start - 1 + before.length)]);
    toast(`${found.length ? t('표·차트 {n}개를 지금 값으로 바꿨습니다 — 글에 옛 값이 {m}곳 남았습니다 (상태줄에 목록)', { n: plan.length, m: found.length })
      : t('표·차트 {n}개를 지금 값으로 바꿨습니다 — 글 속의 숫자도 함께 보세요', { n: plan.length })}${left}`, '', 6000);
  } catch (e) {
    toast(t('저장하지 못했습니다: {error}', { error: /** @type {any} */ (e).message }), 'error');
  }
}

/** 글에 남은 옛 값을 지금 값으로 (S13) — 고른 것만, 저장 한 번에 되돌리기 한 걸음. 뜻이 맞는지는 사람이 읽는다 */
async function swap(pane, picks) {
  if (!canEdit(pane)) { toast(t('지금은 이 문서를 고칠 수 없습니다 — 고치던 줄을 마친 뒤 다시 하세요')); return; }
  const start = Math.min(...picks.map((x) => x.line));
  const before = pane.source.lines.slice(start - 1, Math.max(...picks.map((x) => x.line)));
  const after = before.slice();
  for (const x of picks) after[x.line - start] = swapOld(after[x.line - start], x.was, x.now);
  if (after.every((s, i) => s === before[i])) return;
  try {
    if (!await replaceLines(pane, docPath(pane), start, before, after)) { toast(t('다른 곳에서 문서가 바뀌어 하지 않았습니다 — F5 를 누르면 다시 불러옵니다'), 'error'); return; }
    followLine(start);
    toast(picks.length > 1 ? t('글 속의 값 {n}곳을 바꿨습니다 — 앞뒤 글의 뜻도 맞는지 읽어 보세요 (Ctrl+Z 로 되돌립니다)', { n: picks.length })
      : t('{was} 을(를) {now} 로 바꿨습니다 — 앞뒤 글의 뜻도 맞는지 읽어 보세요 (Ctrl+Z 로 되돌립니다)', { was: picks[0].was, now: picks[0].now }), '', 6000);
  } catch (e) {
    toast(t('저장하지 못했습니다: {error}', { error: /** @type {any} */ (e).message }), 'error');
  }
}

/** 옛 값 모두 — 어디의 무엇이 바뀌는지 보이고 묻는다 */
function swapAll(pane, left) {
  const some = left.slice(0, 12).map((x) => `${t('{a}행', { a: x.line })}: ${x.was} → ${x.now}`).join('\n');
  if (window.confirm(`${t('글 속의 옛 값 {n}곳을 지금 값으로 바꿀까요? 우연히 같은 수가 섞여 있지 않은지 보세요.', { n: left.length })}\n\n${some}${left.length > 12 ? '\n…' : ''}`)) swap(pane, left);
}

/** 잇는 주석만 지운다 — 자료 글과 표는 그대로 */
async function cut(pane, s) {
  if (!canEdit(pane)) return;
  const line = pane.source.lines[s.line - 1];
  if (await replaceLines(pane, docPath(pane), s.line, [line], [unlink(line)])) toast(t('분석과의 연결을 끊었습니다 — 표와 자료 글은 그대로입니다 (Ctrl+Z 로 되돌립니다)'));
}

/** 분석 공간의 그 객체 창에 그 보기를 */
async function openSource(pane, s) {
  const { tab } = pane;
  if (!s.file) { toast(s.note || t('작업 파일이 없습니다: {path}', { path: s.path })); return; }
  showSpace('ext');
  try {
    await openView(tab, s.file.path, namesIn(s.view, await namesNow(tab, s.file)), s.view);
  } catch (e) {
    toast(/** @type {any} */ (e).message, 'error');
  }
}

/** 이어진 표·차트 하나의 할 일. all: '모두' 도 */
function actionsOf(pane, s, all = true) {
  /** @type {MenuItem[]} */
  const items = [];
  const edit = canEdit(pane);
  if (edit && s.state === 'changed') {
    items.push(edited(s)
      ? { label: t('손으로 고친 값을 버리고 다시 보내기'), tip: t('이 표·차트를 지금 분석의 값으로 바꿉니다 — Ctrl+Z 로 되돌립니다'), action: () => resend(pane, [s], true) }
      : { label: t('다시 보내기 — 지금 값으로'), tip: t('이 표·차트만 바꿉니다. 고쳐 쓴 캡션과 자료 글, 열 맞춤은 둡니다'), action: () => resend(pane, [s]) });
    const more = waiting(pane);
    if (all && more.length > 1) items.push({ label: t('낡은 것 모두 다시 보내기 ({n})', { n: more.length }), action: () => resend(pane, more) });
  }
  if (!solo) items.push({ label: t('분석에서 열기'), hint: basename(s.file?.path || s.path), tip: `${s.file?.path || s.path} · ${s.view}`, action: () => openSource(pane, s) });
  if (edit) items.push({ label: t('분석과의 연결 끊기'), tip: t('표와 자료 글은 그대로 두고, 낡았는지 견주지 않습니다'), action: () => cut(pane, s) });
  return items;
}

function onMarkClick(e) {
  const mark = /** @type {HTMLElement} */ (e.target).closest?.('.st-src');
  if (!mark) return;
  const pane = S.pane;
  const s = sourcesOf(pane).find((x) => x.line === Number(mark.dataset.line));
  if (!s) return;
  e.preventDefault();
  e.stopPropagation();
  const r = screenRect(mark);
  showMenu(r.left, r.bottom + 2, [{ header: STATE()[s.state] }, ...[s.note, diffText(pane, s)].filter(Boolean).map((header) => ({ header })), ...actionsOf(pane, s)]);
}

function statusMenu() {
  const pane = S.pane;
  const list = sourcesOf(pane);
  if (!list.length) return;
  /** @type {MenuItem[]} */
  const items = [];
  for (const state of ORDER) {
    const part = list.filter((s) => s.state === state);
    if (!part.length) continue;
    if (items.length) items.push('-');
    items.push({ header: `${STATE()[state]} ${part.length}` });
    for (const s of part.slice(0, 30)) items.push({ label: nameOf(s), hint: basename(s.file?.path || s.path), tip: tipOf(pane, s), action: () => followLine(s.from) });
  }
  const left = leftIn(pane);
  if (left.length) {
    items.push('-', { header: t('글에 남은 옛 값 {n} — 다시 보낸 표에서 바뀐 수입니다', { n: left.length }) });
    for (const x of left.slice(0, 20)) items.push(/** @type {MenuItem} */ ({ label: `${x.was} → ${x.now}`, hint: t('{a}행', { a: x.line }), tip: pane.source.lines[x.line - 1].trim().slice(0, 200),
      ...(canEdit(pane) ? { sub: () => [{ label: t('그 줄로 가기'), action: () => followLine(x.line) }, { label: t('이 값을 {now} 로 바꾸기', { now: x.now }), action: () => swap(pane, [x]) }] } : { action: () => followLine(x.line) }) }));
    if (left.length > 1 && canEdit(pane)) items.push({ label: t('옛 값 모두 바꾸기 ({n})…', { n: left.length }), action: () => swapAll(pane, left) });
  }
  const old = waiting(pane);
  items.push('-');
  if (old.length && canEdit(pane)) items.push({ label: t('낡은 것 모두 다시 보내기 ({n})', { n: old.length }), tip: t('손으로 고친 것은 두고 알립니다 — Ctrl+Z 로 되돌립니다'), action: () => resend(pane, old) });
  items.push({ label: t('다시 견주기'), action: () => check(pane) });
  const r = button.getBoundingClientRect();
  showMenu(r.left, r.top, items);
}

/** 화면이 이어진 뒤 (독립창에서도 — 분석에서 열기만 빠진다) */
export function initSources() {
  button = document.createElement('button');
  button.id = 'lec-st-sent';
  button.className = 'st-edit st-sent';
  button.hidden = true;
  button.append(document.createElement('span'));
  document.getElementById('lec-st-claims')?.after(button);
  button.addEventListener('click', statusMenu);
  document.getElementById('lec-panes')?.addEventListener('click', onMarkClick, true);
  addDocItems(([a, b]) => {
    const pane = S.pane;
    const s = sourcesOf(pane).find((x) => x.from <= b && a <= x.to);
    if (s) return ['-', ...actionsOf(pane, s, false)];
    const left = pane && docPath(pane) && pane.source?.path === docPath(pane) && canEdit(pane) ? leftIn(pane).filter((x) => a <= x.line && x.line <= b).slice(0, 4) : [];
    return left.length ? ['-', ...left.map((x) => ({ label: t('옛 값 {was} 을(를) {now} 로 바꾸기', { was: x.was, now: x.now }), tip: t('분석에서 다시 보낸 표에서 바뀐 수입니다'), action: () => swap(pane, [x]) }))] : [];
  });
  addExportNote((pane) => {   // 내보내기 전에 — 막지 않고 알리기만
    const list = sourcesOf(pane);
    const bad = list.filter((s) => s.state === 'changed' || s.state === 'stale' || s.state === 'gone').length;
    const left = list.length ? leftIn(pane).length : 0;
    if (!bad && !left) return null;
    return { text: [bad ? t('분석과 다른 표·차트 {n}개가 들어 있습니다', { n: bad }) : '', left ? t('글에 옛 값이 {n}곳 남아 있습니다', { n: left }) : ''].filter(Boolean).join(' · '),
      label: t('무엇인지 보기'), run: () => requestAnimationFrame(statusMenu) };
  });
  on('rendered', (pane) => check(pane));
  on('view', renderStatus);
  on('pane', renderStatus);
  on('editor', renderStatus);
  on('touched', recheck);
  on('others', recheck);
  on('tab', recheck);
}

/** 쓸 equion 을 안 뒤 — 먼저 그려진 문서들 */
export const checkAll = () => { for (const tab of S.tabs) for (const p of tab.panes || []) if (p.source?.lines) check(p); };
