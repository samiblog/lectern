// 폼 (S2 · 옛 D252): 칸 · 처음 값 · 이름 후보 · 미리보기 · 오류 · 단추 글은 모두 equion 이 보내고, 여기는 화면 낱말(data.js 의 V2_UI)대로 그리고
// 적은 값을 돌려보내기만 한다. 살아 있는 칸(live)이 바뀌면 다시 묻는다. 실행은 windows.js 가 — 이 모듈은 창(w)의 폼 자리만 안다.
// 미리보기가 차트면 (S7) 새 차트를 보이지 않게 그린 뒤 바꿔 끼운다 — 칸을 고칠 때마다 깜박이지 않고, 틀린 값을 적는 동안에는 마지막 차트가 흐리게 남는다.

import { html, setHtml } from '/static/js/html.js';
import { getJSON } from '/static/js/api.js';
import { projectFiles } from '/static/js/putmenu.js';
import { $$, dirname } from '/static/js/util.js';
import { t } from '/static/js/i18n.js';
import { call } from './engine.js';
import { V2_UI, groupSections, layoutSections, foldersOf, acceptsFile } from './data.js';
import { doAttr, smallMd, drawMd } from './blocks.js';

export const formBox = (w) => /** @type {HTMLFormElement} */ (w.view.querySelector('.eq-form'));
export const runInfo = (w) => /** @type {HTMLElement | null} */ (w.view.querySelector('.eq-run-info'));

/** 지금 보던 폴더 — 보고서 공간에서 보던 문서·폴더 (새 파일의 '둘 곳' 처음 값) */
function viewFolder(tab) {
  const c = tab.pane?.current;
  if (!c) return '';
  if (c.type === 'overview' || c.type === 'parts') return c.path || '';
  return (c.type === 'doc' || c.type === 'code') && c.path ? dirname(c.path) : '';
}
export const startContext = (tab) => { const folder = viewFolder(tab); return folder ? { folder } : {}; };
const formContext = (w) => (w.path ? { name: w.names.length === 1 ? w.names[0] : '' } : startContext(w.tab));

/** 폴더 고르기의 목록 — '새 문서'와 같은 폴더들 (빈 폴더도 — D114), 못 받으면 파일들의 폴더 */
async function folderChoices(tab, files) {
  try {
    const { folders } = await getJSON(`/api/folders?p=${encodeURIComponent(tab.id)}`);
    return [...folders].filter(Boolean).sort((a, b) => a.localeCompare(b));
  } catch {
    return foldersOf(files.map((f) => f.path));
  }
}

/** 폼을 연다 — 처음 값·이름 후보·도움말은 equion 이. 오류는 던진다 */
export async function openForm(w, action, values = {}) {
  Object.assign(w, { lastSent: '', runNote: '', touched: false });
  w.formSeq += 1;
  const seq = w.formSeq;
  const args = { action, values, context: formContext(w) };
  if (w.path) args.path = w.path;
  const f = await call(w.tab, 'form', args);
  if (seq !== w.formSeq || !w.el.isConnected) return false;
  if (w.touched && w.form?.action === action) { refreshForm(w, ''); return false; }   // 같은 폼이 이미 열려 있어 기다리는 사이 거기에 적었다 — 빈 폼으로 덮지 않는다
  await drawForm(w, f);
  return true;
}

/** 폼을 연 단추를 눌린 모양으로 — 무엇을 적고 있는지 할 일의 줄에서도 보이게 */
export function markForm(w) {
  for (const b of $$('.eq-verbs [data-do]', w.view)) b.classList.toggle('open', !!w.form && b.dataset.do === w.formBy);
}

export function closeForm(w) {
  w.formSeq += 1;
  clearTimeout(w.liveTimer);
  Object.assign(w, { form: null, touched: false, runNote: '', chart: null });
  const form = formBox(w);
  form.hidden = true;
  form.classList.remove('eq-charted');
  setHtml(form, '');
  markForm(w);
}

/** 연 폼의 첫 칸으로 — 폼이 보이게 */
export function focusForm(w) {
  const el = /** @type {HTMLElement | null} */ (formBox(w).querySelector('input:not([type=hidden]), textarea, select, .eq-pick'));
  if (!el) return;
  el.focus({ preventScroll: true });
  formBox(w).scrollIntoView({ block: 'nearest' });
}

export function readForm(w) {
  const values = { ...(w.values || {}) };   // 칸이 없는 값(equion 이 기억할 것)도 그대로 돌려보낸다
  for (const el of /** @type {any[]} */ ($$('[name]', formBox(w)))) values[el.name] = el.type === 'checkbox' ? el.checked : el.value;
  return values;
}

function rememberFocus(form) {
  const el = /** @type {any} */ (document.activeElement);
  if (!el || !form.contains(el)) return null;
  let start = null;
  let end = null;
  try { start = el.selectionStart; end = el.selectionEnd; } catch { /* 고르기 칸 */ }
  return { name: el.name || '', pick: el.dataset?.pick ? `${el.dataset.pick}\u0000${el.dataset.value}` : '', start, end };
}

function restoreFocus(form, at) {
  if (!at) return;
  const el = /** @type {any} */ (at.pick ? $$('[data-pick]', form).find((b) => `${b.dataset.pick}\u0000${b.dataset.value}` === at.pick)
    : $$('[name]', form).find((x) => /** @type {any} */ (x).name === at.name && /** @type {any} */ (x).type !== 'hidden'));
  if (!el) return;
  el.focus();
  try { if (at.start != null && el.setSelectionRange) el.setSelectionRange(at.start, at.end); } catch { /* 수 칸 */ }
}

/** 폼을 그리는 데 쓸 프로젝트의 파일·폴더 (project-file · project-folder 칸이 있을 때만 받는다) */
async function formLists(w, f) {
  const has = (kind) => (f.fields || []).some((x) => x.kind === kind);
  const files = has('project-file') || has('project-folder') ? await projectFiles().catch(() => []) : [];
  return { w, files, dirs: has('project-folder') ? await folderChoices(w.tab, files) : [] };
}

/** equion 이 보낸 폼을 그린다 — 절(1·2·3)마다, '더 보기'에 접은 칸, 미리보기, 만들 수 없으면 까닭.
 * 목록(lists)을 받아 둔 뒤 기다림 없이 그린다 — 기다리는 사이 사람이 적은 글자를 덮지 않게 (그 확인은 부르는 쪽이) */
async function drawForm(w, f, lists = null) {
  const ctx = lists || await formLists(w, f);
  w.form = f;
  w.values = { ...(f.values || {}) };
  const form = formBox(w);
  const focus = rememberFocus(form);
  form.hidden = false;
  markForm(w);
  form.classList.toggle('eq-new', f.scope === 'project');
  const pv = f.preview || null;
  const chart = pv?.kind === 'chart';   // 차트는 칸들 옆에 (좁으면 위에) — 고치는 동안 늘 보이게
  form.classList.toggle('eq-charted', chart);
  const file = f.scope === 'file';
  const parts = [html`<div class="eq-form-head"><b>${f.title || ''}</b>${file ? html` <code>${f.action}</code>` : ''}<span class="eq-help">${f.help || ''}</span>${file ? html`<button type="button" class="text-btn" data-act="close-form" title="Esc">${t('닫기')}</button>` : ''}</div>`];
  if (chart) parts.push(previewHtml(pv));
  let shown = chart || !pv;
  const body = [];
  for (const part of layoutSections(groupSections(f.fields || []))) {
    if ('rows' in part) {
      body.push(html`<div class="eq-section eq-rows">${part.rows.map((r) => rowHtml(r, ctx))}</div>`);
      continue;
    }
    const s = part.section;
    if (!shown && [...s.fields, ...s.more].some((x) => x.name === pv.before)) { body.push(previewHtml(pv)); shown = true; }
    const open = s.more.some((x) => x.error || (x.value ?? '') !== '');
    body.push(html`<div class="eq-section">${s.title ? html`<div class="eq-section-title">${s.title}</div>` : ''}${s.fields.length ? html`<div class="eq-fields">${s.fields.map((x) => field(x, ctx))}</div>` : ''}${s.more.length ? html`<details class="eq-more"${open ? html` open` : ''}><summary>${t('더 보기')}</summary><div class="eq-fields">${s.more.map((x) => field(x, ctx))}</div></details>` : ''}</div>`);
  }
  if (!shown) body.push(previewHtml(pv));
  if (f.example) body.push(html`<p class="eq-example">${t('예:')} <code>${f.example}</code></p>`);
  body.push(html`<div class="eq-form-acts"><button type="submit" class="primary"${f.ready === false ? html` disabled` : ''}>${f.submit || t('실행')}</button><span class="eq-run-info" aria-live="polite">${f.ready === false && f.why ? f.why : (w.runNote || '')}</span>${file ? html`<button type="button" class="text-btn" data-act="stop" hidden>${t('그만두기')}</button>` : ''}</div>`);
  parts.push(html`<div class="eq-form-body">${body}</div>`);
  setHtml(form, parts);
  placeChart(w, chart ? pv : null);
  restoreFocus(form, focus);
}

/** 한 줄에 놓는 절 — 이름과 칸들. 칸 이름은 첫 줄에만 보이고 나머지 줄에서는 읽어 주기만 한다 */
function rowHtml({ section, head }, ctx) {
  return html`<div class="eq-row${head ? ' head' : ''}" role="group" aria-label="${section.title}"><span class="eq-row-title" title="${section.title}">${section.title}</span><div class="eq-row-fields">${section.fields.map((x) => field({ ...x, help: '', tip: x.help }, ctx))}</div></div>`;
}

// ---- 차트 미리보기 (S7) -------------------------------------------------------------------

/** 그려 둔 차트를 새 폼의 자리에 옮기고, 글이 달라졌으면 새로 그린다. 틀린 값이면 마지막 차트를 흐리게 */
function placeChart(w, pv) {
  const slot = formBox(w).querySelector('.eq-chart-slot');
  if (!slot || !pv) { w.chart = null; return; }
  if (!w.chart) {
    const host = document.createElement('div');
    host.className = 'eq-chart-host';
    w.chart = { host, md: '', seq: 0 };
  }
  slot.replaceWith(w.chart.host);
  w.chart.host.classList.toggle('old', !!pv.bad);
  if (!pv.bad && pv.md !== w.chart.md) drawChart(w, pv.md);
}

async function drawChart(w, md) {
  const c = w.chart;
  c.md = md;
  c.seq += 1;
  const seq = c.seq;
  const next = document.createElement('div');
  next.className = 'eq-md eq-chart-next';
  c.host.append(next);
  await drawMd(next, md, { tab: w.tab, path: w.path });
  if (w.chart !== c || seq !== c.seq) { next.remove(); return; }   // 그리는 사이 더 고쳤다
  for (const x of [...c.host.children]) if (!x.classList.contains('eq-chart-next')) x.remove();
  next.classList.remove('eq-chart-next');
}

/** 화면의 스타일이 바뀌었다 — 차트를 그 색으로 다시 */
export function restyleForm(w) {
  if (w.chart?.md) drawChart(w, w.chart.md);
}

function previewHtml(pv) {
  const acts = pv.actions || [];
  const chart = pv.kind === 'chart';
  const inside = chart ? [pv.bad ? html`<p class="eq-err" role="status">${pv.md}</p>` : '', html`<div class="eq-chart-slot"></div>`] : html`<div class="eq-md">${smallMd(pv.md)}</div>`;
  return html`<div class="eq-preview${chart ? ' eq-chart' : ''}${pv.bad ? ' bad' : ''}"><div class="eq-preview-title">${t('미리보기')}</div>${inside}${acts.length ? html`<div class="eq-button-row">${acts.map((a) => html`<button type="button" class="parts-send" data-do="${doAttr(a.do)}">${a.label}</button>`)}</div>` : ''}</div>`;
}

/** 칸 하나 — 낱말(kind)대로. 모르는 칸은 글 칸 */
function field(f, ctx) {
  const kind = V2_UI.fields.includes(f.kind) ? f.kind : 'text';
  const name = String(f.name || '');
  const val = f.value ?? '';
  const tip = f.tip || f.help || '';
  const need = f.required ? html`<b aria-label="${t('꼭 적기')}">*</b>` : '';
  const err = f.error ? html`<small class="eq-err">${f.error}</small>` : '';
  const help = f.help ? html`<small>${f.help}</small>` : '';
  if (kind === 'check') {
    return html`<label class="eq-field eq-check" data-field="${name}" data-kind="check" title="${tip}"><input type="checkbox" name="${name}"${val === true ? html` checked` : ''}> <span>${f.label}</span>${err}${help}</label>`;
  }
  const picks = (choices, cls, desc) => html`<div class="${cls}" role="radiogroup" aria-label="${f.label}">${choices.map((c) => {
    const on = String(val) === String(c.value);
    return html`<button type="button" class="eq-pick${on ? ' on' : ''}" role="radio" aria-checked="${on ? 'true' : 'false'}" data-pick="${name}" data-value="${c.value}" title="${c.desc || ''}"><b>${c.label}</b>${desc && c.desc ? html`<small>${c.desc}</small>` : ''}</button>`;
  })}</div><input type="hidden" name="${name}" value="${val}">`;
  let input;
  if (kind === 'cards') input = picks(f.choices || [], 'eq-cards', true);
  else if (kind === 'buttons') input = picks(f.choices || [], 'eq-seg', false);
  else if (kind === 'project-file') {
    const list = ctx.files.filter((x) => acceptsFile(x.path, f.accept)).map((x) => x.path).sort((a, b) => a.localeCompare(b));
    input = list.length ? picks(list.map((p) => ({ value: p, label: p })), 'eq-files', false)
      : html`<p class="eq-empty">${f.empty || t('이 프로젝트에 맞는 파일이 없습니다')}</p><input type="hidden" name="${name}" value="${val}">`;
  } else {
    let box;
    if (kind === 'textarea') box = html`<textarea name="${name}" rows="${f.rows || 3}" spellcheck="false" placeholder="${f.placeholder || ''}">${val}</textarea>`;
    else if (kind === 'number') box = html`<input type="number" name="${name}" value="${val}" placeholder="${f.placeholder || ''}"${f.step ? html` step="${f.step}"` : ''}${f.min != null ? html` min="${f.min}"` : ''}${f.max != null ? html` max="${f.max}"` : ''}>`;
    else if (kind === 'select') box = html`<select name="${name}">${(f.choices || []).map((c) => html`<option value="${c.value}" title="${c.desc || ''}"${String(val) === String(c.value) ? html` selected` : ''}>${c.label}</option>`)}</select>`;
    else if (kind === 'project-folder') {
      const dirs = val && !ctx.dirs.includes(val) ? [...ctx.dirs, val] : ctx.dirs;
      box = html`<select name="${name}"><option value="">${f.placeholder || t('(맨 위)')}</option>${dirs.map((d) => html`<option value="${d}"${d === val ? html` selected` : ''}>${d}</option>`)}</select>`;
    } else {
      const listId = f.suggest?.length ? `eq-${ctx.w.id}-${name.replace(/[^\w-]/g, '_')}` : '';
      box = html`<input type="text" name="${name}" value="${val}" spellcheck="false" placeholder="${f.placeholder || ''}"${listId ? html` list="${listId}"` : ''}>${listId ? html`<datalist id="${listId}">${f.suggest.map((s) => html`<option value="${s}"></option>`)}</datalist>` : ''}`;
      if (f.suffix) box = html`<span class="eq-inline">${box}<span class="eq-suffix">${f.suffix}</span></span>`;
    }
    return html`<label class="eq-field${f.error ? ' has-err' : ''}" data-field="${name}" data-kind="${kind}" title="${tip}"><span class="eq-label">${f.label}${need}</span>${box}${err}${help}</label>`;
  }
  return html`<div class="eq-field${f.error ? ' has-err' : ''}" data-field="${name}" data-kind="${kind}" title="${tip}"><span class="eq-label">${f.label}${need}</span>${input}${err}${help}</div>`;
}

// ---- 살아 있는 칸 ----------------------------------------------------------------------

const fieldOf = (w, name) => (w.form?.fields || []).find((x) => x.name === name) || null;

/** 카드·단추·파일 고르기를 눌렀다 — 값을 넣고, 살아 있는 칸이면 equion 에 다시 묻는다 */
export function pickValue(w, btn) {
  const form = formBox(w);
  const name = btn.dataset.pick;
  const input = /** @type {HTMLInputElement | undefined} */ ($$('input[type=hidden]', form).find((x) => /** @type {any} */ (x).name === name));
  if (!input) return;
  w.touched = true;
  input.value = btn.dataset.value;
  for (const b of $$('[data-pick]', form)) {
    if (/** @type {HTMLElement} */ (b).dataset.pick !== name) continue;
    b.classList.toggle('on', b === btn);
    b.setAttribute('aria-checked', b === btn ? 'true' : 'false');
  }
  if (fieldOf(w, name)?.live) refreshForm(w, name);
}

export function onFormInput(w, e) {
  w.touched = true;
  const el = /** @type {any} */ (e.target);
  if (!el?.name || !fieldOf(w, el.name)?.live) return;
  const typing = el.tagName === 'TEXTAREA' || /^(text|number|search)$/.test(el.type || '');
  if (e.type === 'input' && typing) {   // 적는 동안은 잠시 쉬면
    clearTimeout(w.liveTimer);
    w.liveTimer = setTimeout(() => refreshForm(w, el.name), 450);
  } else if (e.type === 'change') refreshForm(w, el.name);
}

/** 값이나 파일이 바뀌었다 — 그 값으로 폼을 다시 받는다 (처음 값·이름·미리보기·오류). 그사이 더 적었으면 다시 */
export async function refreshForm(w, changed, revision = null) {
  if (!w.form) return;
  clearTimeout(w.liveTimer);
  const values = readForm(w);
  const key = JSON.stringify([changed, values, revision]);
  if (key === w.lastSent) return;
  w.lastSent = key;
  w.formSeq += 1;
  const seq = w.formSeq;
  const args = { action: w.form.action, values, changed, context: formContext(w) };
  if (w.path && w.form.scope === 'file') args.path = w.path;
  let f;
  try {
    f = await call(w.tab, 'form', args);
  } catch { return; }   // 묻지 못했으면 지금 폼 그대로 — 실행할 때 까닭이 나온다
  if (seq !== w.formSeq || !w.form || !w.el.isConnected) return;
  const lists = await formLists(w, f);
  if (seq !== w.formSeq || !w.form) return;
  const now = readForm(w);
  if (JSON.stringify(now) !== JSON.stringify(values)) {   // 그사이 더 적었다 — 그 값으로 다시 (적은 글자를 덮지 않는다), 바뀐 것은 그사이 고친 칸
    const later = Object.keys(now).find((k) => JSON.stringify(now[k]) !== JSON.stringify(values[k])) || changed;
    clearTimeout(w.liveTimer);
    w.liveTimer = setTimeout(() => refreshForm(w, later), 200);
    return;
  }
  await drawForm(w, f, lists);
}
