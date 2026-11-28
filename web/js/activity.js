// 한 일 (D218): Lectern 에서 연 프로젝트에서 만들고 고친 파일과 Claude Code 에 시킨 일을 날짜별로 — 문서 탭 하나의 화면.
// 화면 종류 'activity' (path '' = 이 프로젝트, '*' = Lectern 에서 연 프로젝트 모두) — main.js 가 nav.js 에 등록한 showActivity 가 칸에 그린다
// (doctabs.js: 프로젝트에 탭 하나).
//
// - 재료는 GET /api/activity (lectern/activity.py): 파일의 만든·고친 시각, Claude Code 의 요청 기록·대화 기록(세션 제목·사람이 친 요청·
//   Claude 가 쓴 파일). Lectern 은 따로 적지 않는다 — 볼 때마다 짓는다. 이 화면도 읽기만 한다.
// - 머리: 이 프로젝트 / 모든 프로젝트, 기간(오늘·어제·이번 주·지난 주·이번 달·날 고르기), 거르기, [Markdown 으로 복사]·[AI 에 정리 요청].
// - 날마다(새 날이 위): Claude 세션(제목·시각·요청 수 — [요청 보기]·[이어 하기]) 아래에 그날 그 세션이 만들고 고친 파일,
//   그 밖에 바뀐 문서(만듦·가져옴·고침). 문서가 아닌 파일은 개수로 접어 둔다. 목차 패널에는 날짜.
// - 파일 날짜는 마지막으로 고친 날만 안다 (그 전에 고친 날은 Claude 가 고친 것만 세션으로 보인다). 지운 파일은 Claude 가 쓴 것만 '지금 없음'으로.

import { html, setHtml } from './html.js';
import { S, on, emit } from './store.js';
import { getJSON, revealInExplorer } from './api.js';
import { paneOf } from './panes.js';
import { setToc } from './toc.js';
import { setStatus } from './status.js';
import { clearChanges } from './diffmark.js';
import { setDocSource } from './docmenu.js';
import { pickDate } from './datepick.js';
import { fileIcon, isViewable } from './icons.js';
import { aiCli, aiTool } from './aitool.js';
import { openFolder, selectTab } from './tabs.js';
import { $$, basename, isMd, isHtml, isPdf, copyText, toast, linkHow, middleClickOpens, repeatClick } from './util.js';
import { t, LANG } from './i18n.js';
import { iso, shift, clock, isDoc, rangeOf, firstLine, promptTitle, group, matcher, filterDays } from './activitydata.js';

const ALL = '*';
const isView = (pane) => !!pane?.actv && !!pane.view?.classList.contains('act-view');
const q = (pane, sel) => /** @type {any} */ (pane.view.querySelector(sel));
const samePath = (a, b) => String(a).replace(/\\/g, '/').toLowerCase() === String(b).replace(/\\/g, '/').toLowerCase();

// ---- 날짜 -------------------------------------------------------------------------

const RANGES = () => [
  ['today', t('오늘')], ['yesterday', t('어제')], ['week', t('이번 주')], ['lastweek', t('지난 주')], ['month', t('이번 달')],
];

function dayTitle(key) {
  const [y, m, d] = key.split('-').map(Number);
  const date = new Date(y, m - 1, d);
  const opts = /** @type {Intl.DateTimeFormatOptions} */ ({ month: 'long', day: 'numeric', weekday: 'short', ...(y !== new Date().getFullYear() ? { year: 'numeric' } : {}) });
  return date.toLocaleDateString(LANG === 'en' ? 'en-US' : 'ko-KR', opts);
}

function dayNote(key) {
  const today = new Date();
  if (key === iso(today)) return t('오늘');
  if (key === iso(shift(today, -1))) return t('어제');
  return '';
}

// ---- 상태 -------------------------------------------------------------------------

let lastPreset = 'week';   // 다음에 여는 한 일의 기간 (이번 실행 동안)

/** 칸의 상태 — 범위(path)는 화면의 path, 기간·거르기·펼친 것은 칸마다 */
function stateOf(pane) {
  return (pane.actv ??= { scope: '', preset: lastPreset, day: '', filter: '', data: null, error: '', loading: false, req: 0, open: new Set(), others: new Set(), key: '' });
}

/** 지금 칸의 범위: '' 이 프로젝트, '*' 모두 (showActivity 가 화면의 path 로 정한다) */
const scopeOf = (pane) => stateOf(pane).scope;

/** 파일의 제목 — 열린 프로젝트면 트리의 것(지금 제목), 아니면 서버가 준 기억 */
function titleOf(p, path, given) {
  const tab = S.tabs.find((tb) => tb.id === p.tab) || S.tabs.find((tb) => samePath(tb.root, p.root));
  return tab?.fileMap?.get(path)?.title || given || '';
}

const sessionTitle = (s) => s.title || promptTitle(s.prompts[0]?.text) || t('(요청 없이 쓴 파일)');

/** 거른 날들 (activitydata.js — 파일의 제목은 트리의 것으로) */
const filtered = (days, st) => filterDays(days, st.filter, titleOf);

// ---- 그리기 -----------------------------------------------------------------------

function skeleton(pane) {
  const all = scopeOf(pane) === ALL;
  return [html`<header class="parts-head act-head">
    <div class="parts-top"><h1>${t('한 일')}</h1><span class="act-where"></span></div>
    <div class="parts-mode act-scope" role="tablist" aria-label="${t('범위')}"${pane.tab ? '' : html` hidden`}>
      <button type="button" role="tab" data-scope="" class="${all ? '' : 'active'}" aria-selected="${all ? 'false' : 'true'}" title="${t('이 프로젝트(와 하위 폴더)에서 만들고 고친 것, 여기서 띄운 Claude 세션')}">${t('이 프로젝트')}</button>
      <button type="button" role="tab" data-scope="*" class="${all ? 'active' : ''}" aria-selected="${all ? 'true' : 'false'}" title="${t('Lectern 에서 연 프로젝트 모두 — 열린 탭과 최근에 연 폴더')}">${t('모든 프로젝트')}</button>
    </div>
    <div class="parts-mode act-range" role="tablist" aria-label="${t('기간')}">${RANGES().map(([id, name]) => html`<button type="button" role="tab" data-range="${id}">${name}</button>`)}<button type="button" role="tab" data-range="day" title="${t('하루를 달력에서 고릅니다')}">${t('날 고르기…')}</button></div>
  </header>`, html`<div class="parts-bar act-bar">
    <input class="parts-filter act-filter" type="search" spellcheck="false" autocomplete="off" aria-label="${t('거르기')}" placeholder="${t('문서 이름·제목·요청 글로 거르기')}">
    <span class="tb-spacer"></span>
    <button type="button" class="parts-send" data-act="copy" title="${t('보이는 기록을 일지 모양의 Markdown 으로 복사합니다')}">${t('Markdown 으로 복사')}</button>
    <button type="button" class="parts-send" data-act="ai" title="${t('보이는 기록과 함께 업무 일지로 정리해 달라는 요청 글을 터미널에 넣습니다 (Enter 는 누르지 않음)')}">${t('{cli} 에 정리 요청', { cli: aiCli() })}</button>
    <p class="parts-info act-info" aria-live="polite"></p>
  </div>`, html`<div class="act-list" role="list" aria-label="${t('한 일')}"></div>`];
}

/** 파일 한 줄 */
function fileRow(p, f, label, kind) {
  const title = titleOf(p, f.path, f.title);
  const gone = !!f.gone;
  return html`<li class="act-file${gone ? ' gone' : ''}" data-root="${p.root}" data-path="${f.path}">
    <span class="act-op ${kind}">${label}</span>
    ${gone ? html`<span class="act-name" title="${t('지금은 없는 파일입니다 — 그 뒤 지웠거나 옮겼습니다')}">${f.path}</span><span class="act-gone">${t('지금 없음')}</span>`
    : html`<button type="button" class="act-go" title="${f.path}">${fileIcon(basename(f.path), isMd(f.path) ? 'markdown' : isHtml(f.path) ? 'html' : isPdf(f.path) ? 'pdf' : '', !!f.deck)}<span class="act-name">${f.path}</span></button>${title && title !== basename(f.path) ? html`<span class="act-title">${title}</span>` : ''}`}
  </li>`;
}

const OPS = () => ({ create: t('만듦'), edit: t('고침'), made: t('만듦'), copied: t('가져옴'), changed: t('고침') });

/** 파일 목록 — 문서는 한 줄씩, 그 밖의 파일은 펼치기 전에는 개수로 */
function fileList(p, rows, key, st) {
  const ops = OPS();
  const docs = rows.filter((r) => isDoc(r.path));
  const rest = rows.filter((r) => !isDoc(r.path));
  const open = st.others.has(key) || !!st.filter;
  const kindOf = (r) => r.kind || r.op;
  return html`<ul class="act-files">${docs.map((r) => fileRow(p, r, ops[kindOf(r)], kindOf(r)))}${rest.length && !open
    ? html`<li class="act-rest"><button type="button" class="text-btn act-more" data-key="${key}" title="${rest.slice(0, 30).map((r) => r.path).join('\n')}">${t('그 밖의 파일 {n}개', { n: rest.length })}</button></li>`
    : rest.map((r) => fileRow(p, r, ops[kindOf(r)], kindOf(r)))}</ul>`;
}

/** 세션 한 덩어리 (그날의 것) */
function sessionBlock(x, v, dkey, st) {
  const { s } = v;
  const key = `${dkey}|${x.p.root}|${s.id}`;
  const hit = matcher(st.filter);
  const open = st.open.has(key) || (!!hit && v.prompts.some((pr) => hit(pr.text)));
  const here = x.p.tab && x.p.tab === S.tab?.id;
  const resume = !s.older && here && !s.where && (aiTool() === 'claude' || aiTool() === 'any');
  const time = v.start === v.end ? clock(v.start) : `${clock(v.start)}–${clock(v.end)}`;
  return html`<div class="act-sess" role="listitem" data-key="${key}" data-sid="${s.id}" data-root="${x.p.root}">
    <div class="act-shead">
      <span class="act-badge" title="${t('Claude Code 세션')}">Claude</span>
      <b class="act-stitle" title="${s.title ? s.title : firstLine(s.prompts[0]?.text)}">${sessionTitle(v.prompts.length ? { ...s, prompts: v.prompts } : s)}</b>
      <span class="act-time">${time}</span>
      ${s.where ? html`<span class="act-sub" title="${t('Claude 를 띄운 하위 폴더')}">${s.where}</span>` : ''}
      ${v.prompts.length ? html`<button type="button" class="text-btn act-toggle" aria-expanded="${open ? 'true' : 'false'}">${open ? t('요청 접기') : t('요청 {n}개', { n: v.prompts.length })}</button>` : ''}
      ${resume ? html`<button type="button" class="text-btn act-resume" title="${t('이 세션을 이어 가는 명령을 터미널에 넣습니다 (Enter 는 누르지 않음): {command}', { command: `claude --resume ${s.id}` })}">${t('이어 하기')}</button>` : ''}
      ${s.older ? html`<span class="act-older" title="${t('Claude Code 가 대화 기록을 지워 요청만 남았습니다 — 제목과 쓴 파일을 모릅니다')}">${t('요청 기록만')}</span>` : ''}
    </div>
    ${open && v.prompts.length ? html`<ol class="act-prompts">${v.prompts.map((pr) => html`<li class="${hit && hit(pr.text) ? 'hit' : ''}"><time>${clock(pr.at)}</time><span class="act-ptext" title="${pr.text}">${pr.text}</span></li>`)}</ol>` : ''}
    ${v.writes.length ? fileList(x.p, v.writes, `${key}|w`, st) : ''}
  </div>`;
}

function draw(pane) {
  const st = stateOf(pane);
  const list = q(pane, '.act-list');
  if (!list) return;
  const all = scopeOf(pane) === ALL;
  for (const b of $$('.act-range button', pane.view)) {
    const on3 = b.dataset.range === st.preset;
    b.classList.toggle('active', on3);
    b.setAttribute('aria-selected', on3 ? 'true' : 'false');
  }
  const [from, to] = rangeOf(st.preset, st.day);
  const dayBtn = q(pane, '.act-range [data-range="day"]');
  if (dayBtn) dayBtn.textContent = st.preset === 'day' ? dayTitle(st.day) : t('날 고르기…');
  q(pane, '.act-where').textContent = all ? t('Lectern 에서 연 프로젝트 모두') : (pane.tab?.name || '');
  const info = q(pane, '.act-info');
  if (st.loading && !st.data) {
    info.textContent = t('읽는 중…');
    setHtml(list, '');
    return;
  }
  if (st.error) {
    info.textContent = '';
    setHtml(list, html`<p class="act-empty">${t('한 일을 읽지 못했습니다: {error}. F5 를 누르면 다시 읽습니다', { error: st.error })}</p>`);
    return;
  }
  const days = filtered(group(st.data), st);
  const notes = [];
  for (const p of st.data?.projects || []) {
    if (p.error === 'missing') notes.push(t('{name}: 폴더가 없습니다 — 옮겼거나 지웠거나 드라이브가 연결되지 않았습니다', { name: p.name }));
    else if (p.error === 'slow') notes.push(t('{name}: 응답이 늦어 건너뛰었습니다 — F5 를 누르면 다시 읽습니다', { name: p.name }));
    else if (p.more) notes.push(t('{name}: 파일이 많아 최근 것만 보입니다', { name: p.name }));
  }
  if (st.data && !st.data.claude) notes.push(t("Claude 기록 읽기가 꺼져 있어 파일 날짜만 보입니다 — 설정 창 'AI 도구'"));
  let sessions = 0;
  let docs = 0;
  for (const d of days) for (const x of d.projects) {
    sessions += x.sessions.length;
    docs += x.files.filter((f) => isDoc(f.path)).length + x.sessions.reduce((n, v) => n + v.writes.filter((w) => isDoc(w.path)).length, 0);
  }
  const range = from === to ? dayTitle(from) : `${dayTitle(from)} ~ ${dayTitle(to)}`;
  info.textContent = [range, t('Claude 세션 {n}개', { n: sessions }), t('문서 {n}개', { n: docs }), st.loading ? t('읽는 중…') : '', ...notes].filter(Boolean).join(' · ');
  for (const b of $$('.parts-send', pane.view)) b.disabled = !days.length;
  if (!days.length) {
    setHtml(list, html`<p class="act-empty">${st.filter ? t('거르기에 맞는 것이 없습니다') : t('이 기간에 만들거나 고친 파일도, Claude 에게 시킨 일도 없습니다')}</p>`);
    setToc(pane, null);
    return;
  }
  setHtml(list, days.map((d) => html`<section class="act-day" data-day="${d.key}">
    <h2 class="act-date">${dayTitle(d.key)}${dayNote(d.key) ? html` <small>${dayNote(d.key)}</small>` : ''}</h2>
    ${d.projects.map((x) => html`<div class="act-proj">
      ${all ? html`<h3 class="act-pname" title="${x.p.root}">${x.p.name}</h3>` : ''}
      ${x.sessions.map((v) => sessionBlock(x, v, d.key, st))}
      ${x.files.length ? html`<div class="act-loose" role="listitem"><div class="act-shead"><b>${t('그 밖에 바뀐 파일')}</b></div>${fileList(x.p, x.files, `${d.key}|${x.p.root}|f`, st)}</div>` : ''}
    </div>`)}
  </section>`));
  setToc(pane, pane.view, { title: t('한 일'), items: days.map((d) => ({ level: 0, name: dayTitle(d.key), label: dayNote(d.key), el: list.querySelector(`.act-day[data-day="${d.key}"]`) })) });
  setStatus({ path: all ? t('한 일 — 모든 프로젝트') : t('한 일 — {name}', { name: pane.tab?.name || '' }), info: t('Claude 세션 {n}개', { n: sessions }) }, pane);
}

async function load(pane) {
  const st = stateOf(pane);
  const [from, to] = rangeOf(st.preset, st.day);
  const all = scopeOf(pane) === ALL;
  const key = `${all ? ALL : pane.tab?.id}|${from}|${to}`;
  const req = ++st.req;
  st.loading = true;
  if (st.key !== key) st.data = null;
  st.key = key;
  st.error = '';
  pane.view.dataset.state = 'loading';   // 다 읽었는지 (점검이 기다린다)
  draw(pane);
  try {
    const data = await getJSON(`/api/activity?from=${from}&to=${to}${all ? '' : `&p=${encodeURIComponent(pane.tab?.id || '')}`}`);
    if (req !== st.req || !isView(pane)) return;
    st.data = data;
  } catch (e) {
    if (req !== st.req) return;
    st.error = e.message;
  }
  st.loading = false;
  pane.view.dataset.state = 'ready';
  draw(pane);
}

/**
 * 한 일을 칸(pane)에 그린다 (화면 종류 'activity' — path '' 이 프로젝트, '*' 모두)
 * @param {Pane} pane
 * @param {string} path
 * @param {ShowOptions} [options]
 */
export async function showActivity(pane, path, { scrollTop } = {}) {
  pane.renderId += 1;
  const { view } = pane;
  const st = stateOf(pane);
  const kept = view.classList.contains('act-view') && st.scope === (path === ALL ? ALL : '');
  st.scope = path === ALL ? ALL : '';
  const top = typeof scrollTop === 'function' ? scrollTop() : scrollTop;
  if (!kept) {
    view.className = 'act-view';
    delete view.dataset.docPath;   // 앞에 보던 md 문서의 경로 — 남아 있으면 그 문서의 기능이 이 화면에서 켜진다
    setHtml(view, skeleton(pane));
    q(pane, '.act-filter').value = st.filter;
    setDocSource(pane, null);
    clearChanges(pane);
    st.key = '';
  }
  if (wish) {   // 단추·명령이 청한 기간
    if (wish.preset) { st.preset = wish.preset; st.day = wish.day || ''; }
    wish = null;
  }
  draw(pane);
  if (!kept) pane.scroller.scrollTop = top ?? 0;
  emit('rendered', pane);
  await load(pane);
  return true;
}

// ---- 내보내기: Markdown·AI 요청 ---------------------------------------------------------

/** 보이는 기록을 일지 모양의 Markdown 으로. full: 경로를 전체 경로로 (AI 요청 — 터미널의 도구가 다른 프로젝트의 파일도 찾게) */
function asMarkdown(pane, full = false) {
  const st = stateOf(pane);
  const all = scopeOf(pane) === ALL;
  const days = filtered(group(st.data), st);
  const [from, to] = rangeOf(st.preset, st.day);
  const ops = OPS();
  const where = (p, path) => (full ? `${p.root.replace(/[\\/]+$/, '')}\\${path.replace(/\//g, '\\')}` : path);
  const line = (p, f, kind) => {
    const title = titleOf(p, f.path, f.title);
    return `${ops[kind]}: ${where(p, f.path)}${title && title !== basename(f.path) ? ` — ${title}` : ''}${f.gone ? ` (${t('지금 없음')})` : ''}`;
  };
  const out = [`# ${t('한 일')} — ${from === to ? from : `${from} ~ ${to}`}${all ? '' : ` (${pane.tab?.name || ''})`}`];
  for (const d of days) {
    out.push('', `## ${dayTitle(d.key)}`);
    for (const x of d.projects) {
      if (all) out.push('', `### ${x.p.name}`, '');
      else out.push('');
      for (const v of x.sessions) {
        const time = v.start === v.end ? clock(v.start) : `${clock(v.start)}–${clock(v.end)}`;
        out.push(`- Claude 「${sessionTitle(v.prompts.length ? { ...v.s, prompts: v.prompts } : v.s)}」 ${time}${v.prompts.length ? ` · ${t('요청 {n}개', { n: v.prompts.length })}` : ''}`);
        for (const pr of v.prompts.slice(0, 20)) out.push(`  - ${t('요청')} ${clock(pr.at)}: ${firstLine(pr.text)}`);
        if (v.prompts.length > 20) out.push(`  - ${t('요청 {n}개 더', { n: v.prompts.length - 20 })}`);
        const docs = v.writes.filter((w) => isDoc(w.path));
        for (const w of docs) out.push(`  - ${line(x.p, w, w.op)}`);
        if (v.writes.length > docs.length) out.push(`  - ${t('그 밖의 파일 {n}개', { n: v.writes.length - docs.length })}`);
      }
      const docs = x.files.filter((f) => isDoc(f.path));
      for (const f of docs) out.push(`- ${line(x.p, f, f.kind)}`);
      if (x.files.length > docs.length) out.push(`- ${t('그 밖에 바뀐 파일 {n}개', { n: x.files.length - docs.length })}`);
    }
  }
  return out.join('\n');
}

const summaryPrompt = (record) => `${t("아래는 Lectern 의 '한 일' 기록입니다 — 만들고 고친 파일과 Claude 에게 시킨 요청. 이것과 그 문서들을 읽고 이 기간에 한 일을 업무 일지로 정리해 줘: 일마다 무엇을 위해 무엇을 했는지 한두 줄, 만든 문서, 끝에 남은 일. 파일로 쓰기 전에 먼저 보여 줘.")}\n\n${record}`;

// ---- 누르기 -----------------------------------------------------------------------

/** 파일 열기 — 그 프로젝트가 닫혀 있으면 탭으로 열고, 다른 탭이면 그 탭으로 */
async function goFile(root, path, how = {}) {
  let tab = S.tabs.find((tb) => samePath(tb.root, root));
  if (!tab) {
    if (!(await openFolder(root))) return;
    tab = S.tab;
  } else if (tab !== S.tab) await selectTab(tab);
  if (!tab) return;
  if (isDoc(path)) emit('open', { type: 'doc', path, ...how });
  else if (isViewable(basename(path))) emit('open', { type: 'code', path, ...how });
  else revealInExplorer(path, tab);
}

function paneAt(e) {
  const pane = paneOf(e.target);
  return isView(pane) && pane.view.contains(e.target) ? pane : null;
}

function onClick(e) {
  const pane = paneAt(e);
  if (!pane) return;
  const st = stateOf(pane);
  const el = /** @type {HTMLElement} */ (e.target);
  const scope = el.closest('.act-scope [data-scope]');
  if (scope) {
    if ((scope.dataset.scope === ALL) !== (scopeOf(pane) === ALL)) emit('open', { type: 'activity', path: scope.dataset.scope });
    return;
  }
  const range = el.closest('.act-range [data-range]');
  if (range) {
    if (range.dataset.range === 'day') {
      pickDate({ at: range, value: st.day || iso(new Date()), title: t('한 일을 볼 날') }).then((day) => {
        if (!day || !isView(pane)) return;
        Object.assign(st, { preset: 'day', day });
        load(pane);
      });
      return;
    }
    st.preset = range.dataset.range;
    lastPreset = st.preset;
    load(pane);
    return;
  }
  const act = el.closest('.parts-send');
  if (act && !(/** @type {HTMLButtonElement} */ (act)).disabled) {
    if (act.dataset.act === 'copy') copyText(asMarkdown(pane)).then(() => toast(t('한 일을 Markdown 으로 복사했습니다')));
    else emit('term-paste', summaryPrompt(asMarkdown(pane, true)));   // 터미널에 붙여 넣기 (D51 — Enter 없이)
    return;
  }
  const toggle = el.closest('.act-toggle');
  if (toggle) {
    const key = toggle.closest('.act-sess').dataset.key;
    if (st.open.has(key)) st.open.delete(key);
    else st.open.add(key);
    draw(pane);
    return;
  }
  const more = el.closest('.act-more');
  if (more) {
    st.others.add(more.dataset.key);
    draw(pane);
    return;
  }
  const resume = el.closest('.act-resume');
  if (resume) {
    emit('term-paste', `claude --resume ${resume.closest('.act-sess').dataset.sid}`);   // 터미널에 붙여 넣기 (D51 — Enter 없이)
    return;
  }
  const go = el.closest('.act-go');
  if (go && !repeatClick(e)) {
    const row = go.closest('.act-file');
    goFile(row.dataset.root, row.dataset.path, linkHow(e));
  }
}

function onInput(e) {
  const el = /** @type {HTMLInputElement} */ (e.target);
  if (!el.classList?.contains('act-filter')) return;
  const pane = paneAt(e);
  if (!pane) return;
  stateOf(pane).filter = el.value;
  draw(pane);
}

// ---- 열기 -------------------------------------------------------------------------

let wish = null;   // 다음 그리기에 쓸 기간 {preset, day}

/**
 * 한 일을 연다 — all 이면 Lectern 에서 연 프로젝트 모두, 아니면 이 프로젝트. 프로젝트에 탭 하나 (열려 있으면 그 탭에서 범위만 바꾼다 — doctabs.js)
 * @param {{all?: boolean, preset?: string}} [o]
 */
export function openActivity({ all = false, preset = '' } = {}) {
  if (preset) wish = { preset };
  if (!S.tab && !all) all = true;
  if (!S.tab) {
    toast(t('먼저 프로젝트 폴더를 여세요 — 한 일은 문서 탭에 펼칩니다'));
    return;
  }
  emit('open', { type: 'activity', path: all ? ALL : '' });
}

export function initActivity() {
  const panes = document.getElementById('lec-panes');
  panes.addEventListener('click', onClick);
  panes.addEventListener('input', onInput);
  middleClickOpens(panes, '.act-view .act-go');
  document.getElementById('lec-btn-done')?.addEventListener('click', () => openActivity({ all: true }));   // 툴바 — 모든 프로젝트 (Alt+W)
  on('activity', (o) => openActivity(o || {}));
}
