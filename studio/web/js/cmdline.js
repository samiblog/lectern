// 분석 공간 맨 아래의 명령 줄 (S2 · 옛 D255 · equion D76): 지금 창의 작업 파일에 대고 치는 한 줄 — 친 글은 equion 의 요청 line 으로만 간다.
// 셸이 아니다: 터미널과 잇지 않고, equion 은 자기 파일 명령만 읽는다.
//
// - 무엇을 제안하고 어떻게 읽을지는 모두 equion 이 정한다 (complete — 흐린 글자·제안 목록·설명 줄, line dry — 미리보기, history — 이 파일의 한 일).
//   여기는 그리고 키를 받기만 한다. 요청을 보내고 결과를 그리는 것은 windows.js 가 host 로 넘긴다 (이 모듈은 windows.js 를 부르지 않는다).
// - 줄은 하나 — 창을 바꾸면 그 창의 파일로 바뀌고, 치다 만 글은 파일마다 남는다.
// - 키는 줄에 초점이 있을 때만 — 오른쪽 터미널(PowerShell)과 같은 키다: Enter 실행, Tab·→ 흐린 글자 받기, ↑·↓ 앞의 줄, Ctrl+R 기록, F1 그 명령의
//   설명서, Ctrl+Space 제안, Esc 목록 닫기·비우기. 제안 목록이 저절로 떠도 Enter 는 친 줄을 실행한다 — ↑·↓ 로 고른 것이 있을 때만 그것을 받는다.
// - 친 줄은 프로젝트마다 50줄 (POST /api/equion/lines — config.json, 껐다 켜도).

import { html, setHtml } from '/static/js/html.js';
import { getJSON, postJSON } from '/static/js/api.js';
import { $$, basename } from '/static/js/util.js';
import { t } from '/static/js/i18n.js';
import { stateOf } from './engine.js';
import { replaceRange, restGhost, wantsList, helpTopic } from './data.js';

const ASK_MS = 120;       // 치다가 쉬면 제안
const PREVIEW_MS = 250;   // 치다가 쉬면 미리보기
const KIND_ICON = {
  action: 'i-play', help: 'i-help', series: 'i-series', group: 'i-group', equation: 'i-text', model: 'i-gather', system: 'i-gather', var: 'i-gather',
  vecm: 'i-gather', graph: 'i-chart', table: 'i-table', text: 'i-note', scenario: 'i-scenario', function: 'i-math', option: 'i-minus', choice: 'i-chevron',
  period: 'i-cal', file: 'i-file', analysis: 'i-chart', history: 'i-activity',
};

/**
 * windows.js 가 넘기는 것. run 은 결과를 그리고 {ok} 를, 받지 않은 줄이면 {ok: false, error} 를 돌려준다 (bad: equion 이 틀렸다고 한 줄)
 * @typedef {{path: string, quick: any, call: (op: string, args: any) => Promise<any>, scroller: () => HTMLElement | null,
 *   run: (text: string) => Promise<{ok: boolean, error?: string, bad?: boolean}>, help: (topic: string) => Promise<void>, stop: () => void}} LineHost
 */

let cur = /** @type {any} */ (null);   // 지금 붙어 있는 줄

const alive = (ln) => ln.el.isConnected;

// ---- 붙이고 떼기 -----------------------------------------------------------------------

/**
 * 자리(dock)에 명령 줄을 붙인다 (같은 파일이면 있던 줄 그대로 — 치던 글을 지킨다)
 * @param {HTMLElement} dock
 * @param {any} tab
 * @param {LineHost} host
 */
export function attachLine(dock, tab, host) {
  if (cur && alive(cur) && cur.tab === tab && cur.host.path === host.path) {
    cur.host = host;
    return;
  }
  const focused = !!cur?.el.contains(document.activeElement);
  dropLine();
  const el = document.createElement('div');
  el.className = 'eq-dock';
  const id = 'st-line-pop';
  setHtml(el, html`<div class="eq-pop" id="${id}" hidden></div>
    <div class="eq-line"><b class="eq-cmdmark" aria-hidden="true">${t('명령')}</b><span class="eq-prompt" title="${host.path}"><b>${basename(host.path)}</b> ›</span>
      <span class="eq-linebox"><span class="eq-ghost" aria-hidden="true"><i></i><b></b></span><input type="text" class="eq-input" role="combobox" aria-label="${t('명령 줄')}" aria-autocomplete="both" aria-expanded="false" aria-controls="${id}" spellcheck="false" autocomplete="off" autocapitalize="off" placeholder="${host.quick?.placeholder || ''}"></span>
      <button type="button" class="parts-send" data-line-act="stop" hidden title="${t('하던 계산을 그만둡니다 — 파일은 그대로입니다')}">${t('그만두기')}</button>
      <button type="button" class="parts-send" data-line-act="history" title="${t('기록 — 앞서 친 줄과 이 파일의 한 일 (줄에서 Ctrl+R)')}">${t('기록 보기')}</button>
      <button type="button" class="parts-send" data-line-act="help" title="${t('치던 명령의 설명서, 빈 줄이면 꼴 표 (줄에서 F1)')}" aria-label="${t('명령의 설명서')}">?</button></div>
    <div class="eq-hintline"><span class="eq-hint"></span><span class="eq-pre" role="status"></span></div>`);
  dock.append(el);
  const input = /** @type {HTMLInputElement} */ (el.querySelector('.eq-input'));
  const ln = {
    tab, host, el, input, pop: /** @type {HTMLElement} */ (el.querySelector('.eq-pop')),
    r: null, full: '', pre: null, sel: -1, open: '', muted: -1, recall: -1, draft: '', running: false, asking: false, again: null, putting: false,
    askTimer: 0, preTimer: 0, stopTimer: 0, hist: null,
  };
  cur = ln;
  input.addEventListener('input', () => onInput(ln));
  input.addEventListener('keydown', (e) => onKey(ln, e));
  input.addEventListener('scroll', () => drawGhost(ln));
  input.addEventListener('keyup', (e) => { if (/^(Arrow(Left|Right)|Home|End)$/.test(e.key)) moved(ln); });
  input.addEventListener('click', () => { if (ln.open === 'hist') closePop(ln); moved(ln); });
  input.addEventListener('paste', (e) => {   // 여러 줄을 붙이면 한 줄로 — 그대로 두면 줄 사이가 붙어 버린다
    const text = e.clipboardData?.getData('text/plain') || '';
    if (!/[\r\n]/.test(text)) return;
    e.preventDefault();
    insert(ln, text.trim().replace(/\s*[\r\n]+\s*/g, ' '));
  });
  el.addEventListener('mousedown', (e) => { if (/** @type {HTMLElement} */ (e.target).closest('.eq-pop:not(.hist), .eq-hintline, [data-line-act]')) e.preventDefault(); });   // 초점은 줄에
  el.addEventListener('click', (e) => onClick(ln, e));
  el.addEventListener('dblclick', (e) => {
    const row = /** @type {HTMLElement} */ (e.target).closest('.eq-hist-row');
    if (row) { closePop(ln); submit(ln, /** @type {HTMLElement} */ (row).dataset.cmd || ''); }
  });
  el.addEventListener('focusout', (e) => {
    if (document.hasFocus() && !el.contains(/** @type {Node | null} */ (e.relatedTarget)) && document.activeElement !== input) closePop(ln);
  });
  if (!stateOf(tab).lines) loadLines(tab);
  const draft = stateOf(tab).drafts.get(host.path);
  if (draft) input.value = draft;
  drawHint(ln);
  if (focused) input.focus();   // 줄에서 일하다 창이 바뀌었다 — 초점은 줄에 남는다
}

export function dropLine() {
  const ln = cur;
  if (!ln) return;
  for (const k of ['askTimer', 'preTimer', 'stopTimer']) clearTimeout(ln[k]);
  stateOf(ln.tab).drafts.set(ln.host.path, ln.running ? '' : ln.input.value);
  ln.el.remove();
  cur = null;
}

export const hasLine = () => !!cur && alive(cur);

/** 명령 줄로 초점을 — 줄이 있으면 true (분석 공간에서 / 키, F6) */
export function focusLine() {
  if (!hasLine()) return false;
  cur.input.focus();
  return true;
}

/** 한 줄을 명령 줄에 넣는다 — 실행은 사람이 (출력 기록에서 누르기) */
export function useCommand(text) {
  if (focusLine()) useLine(cur, text);
}

/** 한 줄을 바로 한다 (출력 기록에서 두 번 누르기 · '다시 하기'). 치던 글은 되돌려 둔다 */
export async function runCommand(text) {
  const ln = cur;
  if (!focusLine()) return;
  const kept = ln.input.value.trim() === text.trim() ? '' : ln.input.value;
  await submit(ln, text);
  if (kept && alive(ln) && !ln.input.value) setLine(ln, kept);
}

// ---- 친 줄의 기록 ---------------------------------------------------------------------

async function loadLines(tab) {
  const st = stateOf(tab);
  try {
    st.lines = (await getJSON(`/api/equion/lines?p=${encodeURIComponent(tab.id)}`)).lines;
  } catch { st.lines ??= []; }
}

const linesOf = (ln) => /** @type {{line: string, bad?: boolean}[]} */ (stateOf(ln.tab).lines || []);

function remember(ln, line, bad) {
  const st = stateOf(ln.tab);
  st.lines = [{ line, ...(bad ? { bad: true } : {}) }, ...linesOf(ln).filter((x) => x.line !== line)].slice(0, 50);
  postJSON('/api/equion/lines', { p: ln.tab.id, line, bad: !!bad }).then((r) => { st.lines = r.lines; }).catch(() => {});
}

// ---- 글 바꾸기 ------------------------------------------------------------------------

/** 줄의 from~to 를 text 로 — 초점이 있으면 Ctrl+Z 로 되돌릴 수 있게 브라우저의 넣기로 */
function put(ln, from, to, text) {
  const { input } = ln;
  const next = replaceRange(input.value, from, to, text);
  if (input.value === next.value) { input.setSelectionRange(next.cursor, next.cursor); return; }
  ln.putting = true;
  try {
    let done = false;
    if (document.activeElement === input) {
      input.setSelectionRange(from, to);
      done = document.execCommand(text ? 'insertText' : 'delete', false, text);
    }
    if (!done || input.value !== next.value) input.value = next.value;
    if (document.activeElement === input) input.setSelectionRange(next.cursor, next.cursor);
  } finally {
    ln.putting = false;
  }
}

const setLine = (ln, text) => put(ln, 0, ln.input.value.length, text);

/** 커서 자리에 넣고 친 것처럼 */
function insert(ln, text) {
  put(ln, ln.input.selectionStart ?? ln.input.value.length, ln.input.selectionEnd ?? ln.input.value.length, text);
  onInput(ln);
}

function onInput(ln) {
  if (ln.putting) return;
  ln.recall = -1;
  if (ln.open === 'hist') closePop(ln);
  changed(ln);
}

/** 줄의 글이 바뀌었다 — 앞서 받은 흐린 글자가 이어지면 그대로 두고, 잠시 쉬면 제안과 미리보기를 묻는다 */
function changed(ln) {
  ln.sel = -1;
  ln.pre = null;
  if (!ln.input.value.trim()) {
    ln.r = null;
    ln.muted = -1;
    if (ln.open === 'list') closePop(ln);
  }
  drawGhost(ln);
  drawHint(ln);
  later(ln);
}

function later(ln) {
  clearTimeout(ln.askTimer);
  clearTimeout(ln.preTimer);
  if (!ln.input.value.trim() || ln.running) return;
  ln.askTimer = setTimeout(() => ask(ln), ASK_MS);
  ln.preTimer = setTimeout(() => preview(ln), PREVIEW_MS);
}

/** 커서만 옮겼다 — 그 자리의 제안과 설명 */
function moved(ln) {
  drawGhost(ln);
  if (!ln.input.value.trim() || (ln.r && ln.r.cursor === ln.input.selectionStart && ln.r.text === ln.input.value)) return;
  ln.sel = -1;
  clearTimeout(ln.askTimer);
  if (!ln.running) ln.askTimer = setTimeout(() => ask(ln), ASK_MS);
}

// ---- 제안 · 미리보기 -------------------------------------------------------------------

/** equion 에 제안을 묻는다 — 앞 요청이 끝나지 않았으면 마지막 것만. force: Ctrl+Space (빈 줄이면 기록이 온다) */
async function ask(ln, force = false) {
  if (!alive(ln)) return;
  if (ln.asking) { ln.again = { force: force || !!ln.again?.force }; return; }
  ln.asking = true;
  const text = ln.input.value;
  const cursor = ln.input.selectionStart ?? text.length;
  try {
    const r = await ln.host.call('complete', { path: ln.host.path, text, cursor, history: linesOf(ln).filter((x) => !x.bad).map((x) => x.line) });
    if (alive(ln) && ln.input.value === text && (text.trim() || force)) take(ln, r, force);
  } catch { /* 계산 중(busy)이거나 끊김 — 제안 없이 친다, 다음에 다시 묻는다 */ } finally {
    ln.asking = false;
    const next = ln.again;
    ln.again = null;
    if (next) ask(ln, next.force);
  }
}

function take(ln, r, force) {
  ln.r = r;
  ln.full = r.ghost ? r.text + r.ghost : '';
  ln.sel = -1;
  const from = r.token?.from ?? -1;
  if (ln.muted >= 0 && from !== ln.muted) ln.muted = -1;   // 다음 낱말로 갔다 — 닫아 둔 목록을 다시 낸다
  if (ln.open !== 'hist') {
    if (r.items?.length && (force || (ln.recall < 0 && ln.muted < 0 && wantsList(r) && document.activeElement === ln.input))) openList(ln);
    else closePop(ln);
  }
  drawGhost(ln);
  drawHint(ln);
}

async function preview(ln) {
  const text = ln.input.value.trim();
  if (!alive(ln) || !text || ln.running) return;
  let pre = null;
  try {
    const r = await ln.host.call('line', { path: ln.host.path, text, dry: true });
    pre = r.help ? { text: r.title || t('설명서') } : { text: `→ ${r.command}`, changes: !!r.changes };
  } catch (e) {
    const err = /** @type {any} */ (e);
    if (err.kind === 'input') pre = { text: err.message, soft: true };   // 치는 도중 — 덜 친 것일 뿐이니 흐리게 (Enter 를 친 뒤의 까닭만 붉게)
  }
  if (!alive(ln) || ln.running || ln.input.value.trim() !== text) return;
  ln.pre = pre;
  drawHint(ln);
}

// ---- 그리기 ---------------------------------------------------------------------------

/** 커서가 줄 끝일 때만 보이는 흐린 글자 (없으면 '') */
function ghostOf(ln) {
  const { input } = ln;
  if (input.selectionStart !== input.value.length || input.selectionEnd !== input.value.length) return '';
  return restGhost(ln.full, input.value);
}

function drawGhost(ln) {
  const box = /** @type {HTMLElement} */ (ln.el.querySelector('.eq-ghost'));
  const ghost = ghostOf(ln);
  /** @type {HTMLElement} */ (box.children[0]).textContent = ghost ? ln.input.value : '';
  /** @type {HTMLElement} */ (box.children[1]).textContent = ghost;
  box.style.transform = ln.input.scrollLeft ? `translateX(${-ln.input.scrollLeft}px)` : '';
}

/** 설명 줄 — 왼쪽은 지금 명령의 꼴(칠 칸을 굵게)과 그 칸의 뜻, 오른쪽은 미리보기('→ 명령')나 틀린 까닭 */
function drawHint(ln) {
  const hintBox = /** @type {HTMLElement} */ (ln.el.querySelector('.eq-hint'));
  const preBox = /** @type {HTMLElement} */ (ln.el.querySelector('.eq-pre'));
  const h = ln.input.value.trim() ? ln.r?.hint : null;
  const pre = ln.pre?.soft && (ghostOf(ln) || ln.open === 'list') ? null : ln.pre;   // 이어 칠 것을 보이는 동안은 까닭을 내지 않는다
  const badge = html`<span class="eq-badge" title="${t('Enter 를 누르면 이 파일을 고칩니다 — 한 일에 명령으로 남습니다')}">${t('파일을 고침')}</span>`;
  hintBox.classList.toggle('bad', !!h?.error && !pre && !ln.r?.items?.length);
  if (ln.running) hintBox.textContent = t('계산하는 중…');
  else if (h?.error) hintBox.textContent = pre ? '' : h.error;
  else if (h?.parts) {
    const about = [h.label, h.now?.help].filter(Boolean).join(' · ');
    setHtml(hintBox, [html`<span class="eq-usage">${h.parts.map((p, i) => [i ? ' ' : '', p.current ? html`<b>${p.text}</b>` : p.text])}</span>`,
      about ? html` <span class="eq-about">— ${about}</span>` : '', h.changes && !pre ? badge : '']);
    hintBox.title = [h.usage, h.now ? `${h.now.name}: ${h.now.help}` : '', h.help, h.example ? `${t('예:')} ${h.example}` : ''].filter(Boolean).join('\n');
  } else hintBox.textContent = ln.input.value.trim() ? '' : t('Enter 실행 · Tab 흐린 글자 받기 · ↑ 앞의 줄 · Ctrl+R 기록 · F1 설명서');
  if (!h?.parts) hintBox.title = '';
  preBox.classList.toggle('bad', !!pre?.bad);
  preBox.title = pre?.text || '';
  setHtml(preBox, pre ? [html`<span class="eq-pre-text">${pre.text}</span>`, pre.changes ? badge : ''] : '');
}

function openList(ln) {
  const items = ln.r.items;
  ln.open = 'list';
  ln.pop.className = 'eq-pop';
  ln.pop.setAttribute('role', 'listbox');
  setHtml(ln.pop, items.map((x, i) => html`<div class="eq-sug" role="option" id="${ln.pop.id}-${i}" aria-selected="false" data-i="${i}" title="${x.detail || ''}"><svg class="ficon" aria-hidden="true"><use href="#${KIND_ICON[x.kind] || 'i-text'}"/></svg><span class="eq-sug-label">${x.label}</span><small>${x.detail || ''}</small></div>`));
  ln.pop.hidden = false;
  ln.input.setAttribute('aria-expanded', 'true');
  // 치던 낱말 위에 — 그 앞의 글을 흐린 글자 자리로 재서 (화면을 넘지 않게)
  const probe = /** @type {HTMLElement} */ (ln.el.querySelector('.eq-ghost i'));
  const kept = probe.textContent;
  probe.textContent = ln.input.value.slice(0, ln.r.token?.from ?? 0);
  const x = ln.input.getBoundingClientRect().left - ln.el.getBoundingClientRect().left + probe.offsetWidth - ln.input.scrollLeft;
  probe.textContent = kept;
  ln.pop.style.left = `${Math.max(8, Math.min(x, ln.el.clientWidth - ln.pop.offsetWidth - 8))}px`;
  ln.pop.scrollTop = 0;
}

function closePop(ln) {
  if (!ln.open) return false;
  ln.open = '';
  ln.sel = -1;
  ln.hist = null;
  ln.pop.hidden = true;
  setHtml(ln.pop, '');
  ln.input.setAttribute('aria-expanded', 'false');
  ln.input.removeAttribute('aria-activedescendant');
  return true;
}

function pickAt(ln, i) {
  const rows = $$(ln.open === 'hist' ? '.eq-hist-row' : '.eq-sug', ln.pop);
  if (!rows.length) return;
  ln.sel = (i + rows.length) % rows.length;
  rows.forEach((r, j) => {
    r.classList.toggle('on', j === ln.sel);
    r.setAttribute('aria-selected', j === ln.sel ? 'true' : 'false');
  });
  rows[ln.sel].scrollIntoView({ block: 'nearest' });
  if (rows[ln.sel].id) ln.input.setAttribute('aria-activedescendant', rows[ln.sel].id);
}

// ---- 받기 · 앞의 줄 · 실행 ---------------------------------------------------------------

/** 제안 하나를 받는다 — 치던 낱말(token) 자리에. 기록(빈 줄의 제안)은 줄 전체로 */
function acceptItem(ln, item) {
  if (!item) return;
  const tk = ln.r?.token;
  if (item.kind === 'history' || !tk) setLine(ln, item.insert);
  else put(ln, tk.from, tk.to, item.insert);
  taken(ln);
  changed(ln);
}

/** 받았다 — 받은 낱말의 목록은 다시 띄우지 않는다 (다음 낱말부터) */
function taken(ln) {
  closePop(ln);
  ln.recall = -1;
  ln.muted = ln.r?.token?.from ?? -1;
}

function acceptGhost(ln) {
  const a = ln.r?.accept;
  const rest = ghostOf(ln);
  if (!rest) return false;
  if (a && ln.r.text === ln.input.value) put(ln, a.from, a.to, a.text);   // 대소문자를 파일의 표기로 고쳐 넣는다
  else put(ln, ln.input.value.length, ln.input.value.length, rest);
  taken(ln);
  changed(ln);
  return true;
}

/** ↑·↓ — 앞서 친 줄. 치던 글은 맨 아래에 남아 있다 */
function recall(ln, dir) {
  const list = linesOf(ln);
  const at = ln.recall + dir;
  if (at < -1 || at >= list.length) return;
  if (ln.recall < 0) ln.draft = ln.input.value;
  ln.recall = at;
  setLine(ln, at < 0 ? ln.draft : list[at].line);
  changed(ln);
}

/** 친 줄을 한다. 줄은 바로 비워 다음 줄을 칠 수 있게 하고, equion 이 받지 않으면 그 글과 까닭을 돌려놓는다 */
async function submit(ln, raw = ln.input.value) {
  const text = raw.trim();
  if (!text) return;
  if (ln.running) {
    ln.pre = { text: t('앞의 줄을 계산하는 중입니다 — 끝난 뒤 Enter 를 다시 누르세요'), bad: true };
    drawHint(ln);
    return;
  }
  closePop(ln);
  clearTimeout(ln.askTimer);
  clearTimeout(ln.preTimer);
  ln.running = true;
  Object.assign(ln, { r: null, full: '', pre: null, recall: -1, draft: '', muted: -1 });
  setLine(ln, '');
  drawGhost(ln);
  drawHint(ln);
  const stop = /** @type {HTMLElement} */ (ln.el.querySelector('[data-line-act="stop"]'));
  ln.stopTimer = setTimeout(() => { stop.hidden = false; }, 700);
  let r = /** @type {{ok: boolean, error?: string, bad?: boolean}} */ ({ ok: false });
  try {
    r = await ln.host.run(text);
  } finally {
    ln.running = false;
    clearTimeout(ln.stopTimer);
    stop.hidden = true;
  }
  remember(ln, text, !r.ok && r.bad);
  if (!alive(ln)) return;
  if (!r.ok && !ln.input.value) {   // 그사이 다음 줄을 치기 시작했으면 덮지 않는다 (↑ 로 부를 수 있다)
    setLine(ln, text);
    if (r.error) ln.pre = { text: r.error, bad: true };
    drawHint(ln);
    return;
  }
  drawHint(ln);
  later(ln);   // 계산하는 동안 친 글의 제안
}

async function helpHere(ln) {
  closePop(ln);
  await ln.host.help(helpTopic(ln.input.value));
}

// ---- 기록 창 --------------------------------------------------------------------------

const two = (n) => String(n).padStart(2, '0');
function when(at) {
  const d = new Date(at);
  return Number.isNaN(d.getTime()) ? '' : `${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}:${two(d.getMinutes())}`;
}
export const whoName = (who) => ({ claude: 'Claude', lectern: t('나') }[who] || (who ? t('터미널') : ''));

async function openHistory(ln) {
  if (ln.open === 'hist') { closePop(ln); ln.input.focus(); return; }
  closePop(ln);
  ln.open = 'hist';
  ln.hist = { lines: linesOf(ln), items: null, error: '' };
  ln.pop.className = 'eq-pop hist';
  ln.pop.removeAttribute('role');
  ln.pop.style.left = '';
  setHtml(ln.pop, html`<input type="search" class="eq-hist-find" placeholder="${t('기록에서 찾기')}" aria-label="${t('기록에서 찾기')}" spellcheck="false" autocomplete="off"><div class="eq-hist-list"></div><p class="eq-hist-foot">${t('누르면 줄에 넣고, 두 번 누르면 바로 합니다 · Esc 닫기')}</p>`);
  ln.pop.hidden = false;
  drawHistory(ln);
  const find = /** @type {HTMLInputElement} */ (ln.pop.querySelector('.eq-hist-find'));
  find.addEventListener('input', () => drawHistory(ln));
  find.addEventListener('keydown', (e) => onFindKey(ln, e));
  find.focus();
  const { hist } = ln;
  await Promise.all([
    loadLines(ln.tab).then(() => { hist.lines = linesOf(ln); }),   // 다른 창에서 친 줄도
    ln.host.call('history', { path: ln.host.path, limit: 200 }).then((r) => { hist.items = r.items || []; }, (e) => { hist.items = []; hist.error = /** @type {any} */ (e).message; }),
  ]);
  if (ln.hist === hist) drawHistory(ln);
}

function drawHistory(ln) {
  const { lines, items, error } = ln.hist;
  const word = /** @type {HTMLInputElement} */ (ln.pop.querySelector('.eq-hist-find')).value.trim().toLowerCase();
  const hit = (...xs) => !word || xs.some((x) => String(x || '').toLowerCase().includes(word));
  const mine = lines.filter((x) => hit(x.line));
  const done = (items || []).filter((x) => !x.undone && hit(x.cmd, x.summary, whoName(x.who)));
  const row = (cmd, bad, tip, meta) => html`<button type="button" class="eq-hist-row${bad ? ' bad' : ''}" data-cmd="${cmd}" title="${tip}" tabindex="-1"><code>${cmd}</code>${meta ? html`<small>${meta}</small>` : ''}</button>`;
  ln.sel = -1;
  setHtml(/** @type {HTMLElement} */ (ln.pop.querySelector('.eq-hist-list')), [
    html`<div class="eq-hist-head">${t('여기서 친 줄')}</div>`,
    mine.length ? mine.map((x) => row(x.line, x.bad, x.bad ? t('equion 이 받지 않은 줄입니다') : '', '')) : html`<p class="eq-empty">${word ? t('맞는 줄이 없습니다') : t('아직 친 줄이 없습니다')}</p>`,
    html`<div class="eq-hist-head">${t('이 파일의 한 일')}</div>`,
    items == null ? html`<p class="eq-empty">${t('읽는 중…')}</p>`
      : done.length ? done.map((x) => row(x.cmd, false, x.summary || '', [whoName(x.who), when(x.at), x.summary].filter(Boolean).join(' · ')))
        : html`<p class="eq-empty">${error || (word ? t('맞는 줄이 없습니다') : t('아직 한 일이 없습니다'))}</p>`,
  ]);
}

/** 기록의 한 줄을 명령 줄에 넣는다 — 실행은 사람이 */
function useLine(ln, cmd) {
  ln.input.focus();
  ln.recall = -1;
  setLine(ln, cmd);
  changed(ln);
}

function onFindKey(ln, e) {
  if (e.isComposing || e.keyCode === 229) return;
  const rows = $$('.eq-hist-row', ln.pop);
  if (e.key === 'ArrowDown') pickAt(ln, ln.sel + 1);
  else if (e.key === 'ArrowUp') pickAt(ln, ln.sel < 0 ? rows.length - 1 : ln.sel - 1);
  else if (e.key === 'Enter') {
    const cmd = /** @type {HTMLElement | undefined} */ (rows[Math.max(0, ln.sel)])?.dataset.cmd;
    closePop(ln);
    if (cmd) useLine(ln, cmd);
    else ln.input.focus();
  } else if (e.key === 'Escape' || (e.ctrlKey && e.code === 'KeyR')) {
    closePop(ln);
    ln.input.focus();
  } else if (e.key === 'Tab') ln.input.focus();
  else return;
  e.preventDefault();
  e.stopPropagation();
}

// ---- 이벤트 ---------------------------------------------------------------------------

function onClick(ln, e) {
  const target = /** @type {HTMLElement} */ (e.target);
  const row = /** @type {HTMLElement | null} */ (target.closest('.eq-hist-row'));
  if (row) { useLine(ln, row.dataset.cmd || ''); return; }   // 창은 열어 둔다 — 두 번 누르면 바로 하게
  const sug = /** @type {HTMLElement | null} */ (target.closest('.eq-sug'));
  if (sug) { ln.input.focus(); acceptItem(ln, ln.r?.items?.[Number(sug.dataset.i)]); return; }
  const act = /** @type {HTMLElement | null} */ (target.closest('[data-line-act]'))?.dataset.lineAct;
  if (act === 'history') openHistory(ln);
  else if (act === 'help') { ln.input.focus(); helpHere(ln); } else if (act === 'stop') ln.host.stop();
  else if (target.closest('.eq-prompt, .eq-hintline')) ln.input.focus();
}

function onKey(ln, e) {
  if (e.isComposing || e.keyCode === 229) return;   // 한글 조합 중
  const mod = e.ctrlKey || e.metaKey;
  const plain = !mod && !e.altKey && !e.shiftKey;
  const list = ln.open === 'list';
  const { input } = ln;
  if (e.key === 'Enter' && plain) {
    if (list && ln.sel >= 0) acceptItem(ln, ln.r.items[ln.sel]);
    else if (!e.repeat) submit(ln);
  } else if (e.key === 'Tab' && plain) {
    if (list && ln.sel >= 0) acceptItem(ln, ln.r.items[ln.sel]);
    else if (!acceptGhost(ln) && list) acceptItem(ln, ln.r.items[0]);
  } else if (e.key === 'ArrowRight' && plain && ghostOf(ln)) acceptGhost(ln);
  else if ((e.key === 'ArrowUp' || e.key === 'ArrowDown') && plain) {
    const dir = e.key === 'ArrowDown' ? 1 : -1;
    if (list) pickAt(ln, ln.sel < 0 && dir < 0 ? ln.r.items.length - 1 : ln.sel + dir);
    else recall(ln, -dir);
  } else if (e.key === 'Escape' && plain) {
    if (list) ln.muted = ln.r?.token?.from ?? 0;
    if (!closePop(ln)) {
      if (!input.value) return;   // 빈 줄이면 앱의 Esc
      setLine(ln, '');
      ln.recall = -1;
      changed(ln);
    }
  } else if (mod && !e.altKey && !e.shiftKey && e.code === 'Space') ask(ln, true);
  else if (mod && !e.altKey && !e.shiftKey && e.code === 'KeyR') openHistory(ln);
  else if (e.key === 'F1' && plain) helpHere(ln);
  else if ((e.key === 'PageUp' || e.key === 'PageDown') && plain) {   // 줄에 초점을 둔 채 결과를 넘겨 본다
    const box = ln.host.scroller();
    if (box) box.scrollTop += (e.key === 'PageUp' ? -0.9 : 0.9) * box.clientHeight;
  } else return;
  e.preventDefault();
  e.stopPropagation();
}
