// 따라 해 보기 (D242): 연습 폴더에서 과정을 하나씩 따라 한다. 과제 카드가 할 일 하나를 보이고, 사람이 하면 Lectern 이
// 알아채 ✓ 를 붙이고 다음으로 간다. 과정 문서는 web/help/tutorials/ (꼴은 tutordata.js 맨 위), 연습 폴더는 lectern/practice.py.
//
// - 연습 폴더는 사용자가 과정 창에서 '만들기'를 누를 때만 만든다 (처음 설치할 때는 만들지 않는다). 예제를 복사한 보통 프로젝트라
//   터미널·편집이 된다. 과정은 연습 폴더의 탭에서만 확인한다 — 다른 탭을 고르면 카드가 기다린다.
// - 확인은 앱이 이미 하는 일을 듣는다 (store.onAny 의 이벤트, 눌린 키·누른 곳, 화면의 상태, 파일의 글). 키 입력을 적어 두거나
//   화면 밖으로 보내지 않는다 — 지금 과제를 확인하는 데만 쓰고 다음 과제로 가면 버린다.
// - AI 요청은 '요청 넣기' 단추가 터미널에 넣는다 (Enter 는 사람이 — D51). '막혔어요'는 지금 과제를 붙인 사용법 묻기 (askai.js — D241).

import { S, on, onAny, emit } from './store.js';
import { getJSON, postJSON, saveConfig, remoteMode, native } from './api.js';
import { $, $$, toast, blockedReadOnly } from './util.js';
import { html, raw, setHtml } from './html.js';
import { t, LANG } from './i18n.js';
import { compare, progressOf, keyName, loadCourses as fetchCourses, FIRST, nextCourse, guideNumber } from './tutordata.js';
import { openFolder, selectTab } from './tabs.js';
import { pickFolder } from './folderpick.js';
import { terminalOpen, termsOf, terminalBusy } from './terminal.js';
import { askPrompt } from './askai.js';
import { solo } from './solo.js';
import { clipsOf, loadClips } from './clipstore.js';

const box = () => $('#lec-tutor');
const card = () => $('#lec-tutor-card');

let courses = null;    // 과정 목록 (index.json 차례) — 처음 열 때 받는다
let practice = { dir: '', parent: '', name: '' };   // GET /api/practice
let practiceKnown = false;   // 한 번 받았다 — 가이드의 상태줄 단추가 연습 폴더인지 알려고 (과정 창을 열기 전에도)
let run = null;        // 하는 중인 과정 {course, i, done, since, events, pastes, saved, clicks, keys, snap, files, busy}
let tickTimer = 0;
let pending = 0;       // 확인을 미뤄 둔 타이머 (이벤트가 몰릴 때 한 번만)

const samePath = (a, b) => !!a && !!b && a.replace(/[\\/]+$/, '').toLowerCase() === b.replace(/[\\/]+$/, '').toLowerCase();
const practiceTab = () => S.tabs.find((tb) => samePath(tb.root, practice.dir)) || null;
const onPracticeTab = () => !!S.tab && samePath(S.tab.root, practice.dir);
const visible = (el) => !!el && !el.hidden && !el.closest('[hidden]') && el.getClientRects().length > 0;
const shown = (sel) => $$(sel).some(visible);
const countOf = (sel) => {
  const el = $(sel);
  return visible(el) ? Number((el.textContent.match(/\d+/) || ['0'])[0]) : 0;
};
const inline = (text) => raw(window.DOMPurify.sanitize(window.markdownit({ html: false, linkify: false }).renderInline(String(text || ''))));

/** 과정 목록을 받는다 (영어 화면은 ….en.md 가 있으면 그것) */
async function loadCourses() {
  courses ??= await fetchCourses(LANG);
  return courses;
}

const progress = (c) => progressOf(S.config.tutor_progress, c.id, c.steps.length);
const finished = (c) => progress(c).at >= c.steps.length;

function saveProgress(c, at, skip) {
  const all = { ...(S.config.tutor_progress || {}) };
  all[c.id] = { at, skip: [...new Set(skip)].sort((a, b) => a - b) };
  saveConfig({ tutor_progress: all });
}

// ── 과정 창 ─────────────────────────────────────────────

/** 과정 창을 연다 (시작 화면·탭 막대 ∨·명령 찾기·설명서) */
export async function openTutor() {
  if (solo) {   // 독립창 — 과정은 메인 창에서 (연습 폴더는 메인 창의 탭이다)
    toast(t('따라 해 보기는 메인 창에서 합니다'), 'error');
    return;
  }
  try {
    [practice] = await Promise.all([getJSON('/api/practice'), loadCourses()]);
    practiceKnown = true;
  } catch (e) {
    toast(t('따라 해 보기를 열지 못했습니다: {error}', { error: e.message }), 'error');
    return;
  }
  drawTutor();
  box().hidden = false;
  $('#lec-tutor-list button')?.focus();
}

function closeTutor() {
  box().hidden = true;
}

/** 과정 창 맨 위의 추천 길 (D244) — 처음이면 이 다섯, 다 마쳤으면 다음 추천 하나 */
function pathHtml() {
  const first = FIRST.map((id) => courses.find((c) => c.id === id)).filter(Boolean);
  if (first.every(finished)) {
    const next = nextCourse(courses, finished);
    return next ? html`<div class="lec-tutor-path"><span class="h">${t('다음 추천')}</span>
      <button type="button" class="text-btn" data-act="path" data-id="${next.id}">${next.title}</button></div>` : '';
  }
  const next = first.find((c) => !finished(c));
  return html`<div class="lec-tutor-path"><span class="h">${t('처음이면 이 다섯')}</span><ol>${first.map((c) => html`<li class="${finished(c) ? 'done' : c === next ? 'next' : ''}">
    <button type="button" class="text-btn" data-act="path" data-id="${c.id}">${c.title}</button>${finished(c) ? html`<span class="lec-tutor-ok" aria-label="${t('마침')}">✓</span>` : c === next ? html`<span class="lec-tutor-tag">${t('다음')}</span>` : ''}</li>`)}</ol></div>`;
}

function drawTutor() {
  const groups = [['basic', t('기본 — 손으로')], ['ai', t('AI 와 함께')]];
  const row = (c) => {
    const p = progress(c);
    const done = p.at >= c.steps.length;
    const state = done ? t('마침') + (p.skip.length ? ` · ${t('건너뛴 것 {n}', { n: p.skip.length })}` : '') : p.at ? t('{a}/{b}', { a: p.at, b: c.steps.length }) : '';
    return html`<li data-id="${c.id}" class="${done ? 'done' : ''}">
      <button type="button" class="lec-tutor-go" data-act="go">
        <span class="t">${c.title}${done ? html` <span class="lec-tutor-ok" aria-label="${t('마침')}">✓</span>` : ''}</span>
        <span class="p">${inline(c.intro)}</span>
        <span class="m">${t('{n}분', { n: c.minutes })} · ${t('과제 {n}개', { n: c.steps.length })}${c.ai ? ` · ${t('AI 요청 {n}번', { n: c.ai })}` : ''}${state ? ` · ${state}` : ''}</span>
      </button>
      ${p.at || done ? html`<button type="button" class="text-btn" data-act="again" title="${t('진도를 지우고 처음 과제부터 합니다')}">${t('처음부터')}</button>` : ''}
      ${c.files.length && practice.dir ? html`<button type="button" class="text-btn" data-act="reset" title="${t('이 과정에서 쓰는 파일을 예제의 처음 것으로 되돌립니다: {files}', { files: c.files.join(', ') })}">${t('처음 상태로')}</button>` : ''}
    </li>`;
  };
  setHtml($('#lec-tutor-path'), pathHtml());
  setHtml($('#lec-tutor-list'), groups.map(([g, name]) => {
    const list = courses.filter((c) => c.group === g);
    return list.length ? html`<li class="lec-tutor-head">${name}</li>${list.map(row)}` : '';
  }));
  setHtml($('#lec-tutor-where'), practice.dir
    ? html`<span>${t('연습 폴더')}</span> <code>${practice.dir}</code>`
    : html`<span>${t('연습 폴더가 아직 없습니다 — 과정을 고르면 만들 자리를 묻습니다. 예제를 복사한 폴더라 마음껏 고쳐도 됩니다')}</span>`);
  $('#lec-tutor-make').hidden = true;
}

/** 연습 폴더 만들기 칸 — 자리와 이름을 보이고 '만들기' 를 누를 때만 만든다 */
function askMake(then) {
  const form = $('#lec-tutor-make');
  form.hidden = false;
  $('#lec-tutor-parent').value = practice.parent || '';
  $('#lec-tutor-name').value = practice.name || t('Lectern 연습');
  form.dataset.then = then || '';
  $('#lec-tutor-name').focus();
}

async function makePractice() {
  const form = $('#lec-tutor-make');
  const parent = $('#lec-tutor-parent').value.trim();
  const name = $('#lec-tutor-name').value.trim();
  const btn = $('#lec-tutor-create');
  btn.disabled = true;
  try {
    const r = await postJSON('/api/practice/create', { parent, name });
    practice.dir = r.dir;
    form.hidden = true;
    toast(t('연습 폴더를 만들었습니다: {path}', { path: r.dir }));
    const then = form.dataset.then;
    drawTutor();
    if (then) await startCourse(then);
  } catch (e) {
    toast(t('연습 폴더를 만들지 못했습니다: {error}', { error: e.message }), 'error');
  } finally {
    btn.disabled = false;
  }
}

async function chooseParent() {
  const path = remoteMode() ? await pickFolder() : await native.chooseFolder();
  if (path) $('#lec-tutor-parent').value = path;
}

async function resetCourse(c) {
  if (!window.confirm(t('이 과정에서 쓰는 파일을 예제의 처음 것으로 되돌립니다. 고친 것은 없어집니다.\n\n{files}', { files: c.files.join('\n') }))) return;
  try {
    const r = await postJSON('/api/practice/reset', { course: c.id });
    toast(t('처음 상태로 되돌렸습니다 — 파일 {n}개', { n: r.files.length }));
  } catch (e) {
    toast(t('되돌리지 못했습니다: {error}', { error: e.message }), 'error');
  }
}

// ── 과정 하기 ───────────────────────────────────────────

/** 과정을 시작한다 (진도가 있으면 이어서). 연습 폴더가 없으면 만들 자리를 묻는다 */
async function startCourse(id, { again = false } = {}) {
  const c = courses.find((x) => x.id === id);
  if (!c) return;
  if (!practice.dir) {
    askMake(id);
    return;
  }
  if (again) saveProgress(c, 0, []);
  if (c.files.length) await postJSON('/api/practice/reset', { course: c.id, missing: true }).catch(() => null);   // 없는 연습 파일만 채운다 (화면 언어를 바꾼 뒤 · 지운 파일)
  if (!practiceTab() && !await openFolder(practice.dir)) return;
  closeTutor();
  const tab = practiceTab();
  if (tab && S.tab !== tab) await selectTab(tab);
  const p = progress(c);
  const at = Math.min(p.at, c.steps.length);
  run = null;   // 첫 문서를 여는 것은 첫 과제의 확인에 넣지 않는다
  // 이어 할 때도 그 과정의 문서로 — 다시 불러온 뒤 폴더 개요나 다른 문서에서 이어 해도 카드의 글이 가리키는 곳에서 (D244 사람 시나리오).
  // 과제가 제 문서(open)를 적었으면 beginStep 이 연다
  if (c.start && !c.steps[at]?.open && !(S.view?.type === 'doc' && S.view.path === c.start)) emit('open', { type: 'doc', path: c.start });
  run = { course: c, i: at, skip: p.skip };
  beginStep();
}

/** 지금 과제를 새로 시작한다 — 들은 것을 비우고 파일의 처음 글을 떠 둔다 */
function beginStep() {
  if (!run) return;
  Object.assign(run, { since: Date.now(), events: new Map(), pastes: [], saved: [], clicks: [], keys: [], snap: new Map(), files: new Map(), busy: 0, clipBase: null, passed: false });
  const step = run.course.steps[run.i];
  if (step) {
    if (step.checks.some((ch) => ch.kind === 'clipped')) countClipsLater(run);
    if (step.open && !(S.view?.type === 'doc' && S.view.path === step.open)) emit('open', { type: 'doc', path: step.open });
    for (const ch of step.checks) {
      if (ch.kind === 'changed' || ch.kind === 'edited') snapshot(ch.args[0]);
    }
  }
  drawCard();
  schedule(400);
}

/** 담은 조각의 수 — 이 프로젝트의 모든 근거함 (읽지 않았으면 null) */
function clipCount() {
  const tab = practiceTab();
  if (!tab) return null;
  const st = clipsOf(tab);
  return st.loaded ? st.boxes.reduce((n, b) => n + (b.items?.length || 0), 0) : null;
}

/** 과제를 시작할 때의 조각 수 — 근거함을 다 읽은 뒤에 센다 (읽기만 해도 'clips' 이벤트가 나므로 그것으로는 담은 것을 알 수 없다) */
function countClipsLater(r) {
  const tab = practiceTab();
  if (!tab) return;
  loadClips(tab).then(() => { if (run === r && r.clipBase == null) r.clipBase = clipCount(); }).catch(() => {});
}

async function snapshot(path) {
  const text = await fileText(path, 0);
  if (run) run.snap.set(path, text);
}

/** 연습 폴더에 있는 파일의 글 (없으면 null). ms 안에 받은 것이 있으면 그것을 */
async function fileText(path, ms = 800) {
  const tab = practiceTab();
  if (!tab || !run) return null;
  const kept = run.files.get(path);
  if (kept && Date.now() - kept.at < ms) return kept.text;
  let text = null;
  try {
    text = (await getJSON(`/api/source?p=${encodeURIComponent(tab.id)}&path=${encodeURIComponent(path)}`)).text;
  } catch { /* 없는 파일 */ }
  run?.files.set(path, { text, at: Date.now() });
  return text;
}

const re = (src) => {
  try {
    return new RegExp(src, 'u');
  } catch {
    return /(?!)/;
  }
};

/** 확인 하나 — 참이면 true */
async function passes({ kind, args }) {
  const [a, b] = args;
  switch (kind) {
    case 'open': return S.view?.type === 'doc' && S.view.path === a;
    case 'overview': return S.view?.type === 'overview' && (S.view.path || '') === (a || '');
    case 'view': return S.view?.type === a && (b == null || (S.view.path || '') === b);   // 문서가 아닌 화면 — parts(모아 보기)·clips(근거함)·activity(한 일)… (D244)
    case 'event': return a.split('|').some((name) => (run.events.get(name) || 0) >= Number(b || 1));   // 'manual-page|help-jump' — 어느 것이든
    case 'paste': return run.pastes.some((x) => re(a).test(x.text));
    case 'pastes': return run.pastes.length >= Number(a || 1);
    case 'paste-to': return run.pastes.some((x) => x.n === Number(a) - 1);
    case 'saved': return run.saved.includes(a);
    case 'click': return run.clicks.some((el) => el.isConnected !== false && !!el.closest?.(a));
    case 'key': return run.keys.includes(a);
    case 'sidebar': return (a === 'hidden') === (S.config.sidebar_visible === false);
    case 'panel': return $(`.side-tabs button.active[data-tab="${a}"]`) != null;
    case 'group': return (S.tab?.side?.filesOpen ?? S.config.files_open) === a;
    case 'find': return shown('#lec-findbar') && $('#lec-find-input').value.includes(a);
    case 'search': return !$('#lec-search').hidden && $('#lec-search-input').value.includes(a);
    case 'terminal': return terminalOpen() && !!S.tab?.term;
    case 'terminals': return termsOf(S.tab).filter((x) => x.alive !== false).length >= Number(a || 1);
    case 'busy': return run.busy >= Number(a || 1);   // AI 도구가 도는 터미널 수 ('busy 2' — 둘 다, D244)
    case 'dom': return shown(a);
    case 'nodom': return !shown(a);
    case 'text': return [...document.querySelectorAll(a)].some((el) => visible(el) && re(args.slice(1).join(' ')).test(el instanceof HTMLTextAreaElement || el instanceof HTMLInputElement ? el.value : el.textContent));   // 글 칸은 쓴 글 (메모 — D244)
    case 'lint': return compare(countOf('#lec-st-lint'), a, b);
    case 'asks': return compare(countOf('#lec-st-ask'), a, b);
    case 'clipped': {   // 과제를 시작한 뒤 담은 조각 수 ('clipped 2' — 둘 더, D244)
      const n = clipCount();
      return run.clipBase != null && n != null && n - run.clipBase >= Number(a || 1);
    }
    case 'contains': return re(b).test((await fileText(a)) ?? '');
    case 'lacks': {
      const text = await fileText(a);
      return text != null && !re(b).test(text);
    }
    case 'changed':
    case 'edited': {
      const text = await fileText(a);
      if (text == null || !run.snap.has(a) || text === run.snap.get(a)) return false;
      return kind === 'edited' || !run.saved.includes(a);   // changed: Lectern 이 저장한 것이 아닌 바뀜 (AI 도구가 고침)
    }
    default: return false;
  }
}

function schedule(ms = 150) {
  clearTimeout(pending);
  pending = setTimeout(evaluate, ms);
}

let evaluating = false;
async function evaluate() {
  if (!run || evaluating || run.passed) return;
  const step = run.course.steps[run.i];
  drawWaiting();
  if (!step || !step.checks.length || !onPracticeTab()) return;
  evaluating = true;
  try {
    if (step.checks.some((ch) => ch.kind === 'busy')) run.busy = (await Promise.all(termsOf(S.tab).map((term) => terminalBusy(term).catch(() => false)))).filter(Boolean).length;   // 어느 터미널에서든 AI 도구가 돈다 — 그 수
    let ok = true;
    for (const ch of step.checks) {
      if (!await passes(ch)) {
        ok = false;
        break;
      }
    }
    if (ok && run && run.course.steps[run.i] === step) pass();
  } finally {
    evaluating = false;
  }
}

/** 과제를 마쳤다 — ✓ 를 보이고 잠시 뒤 다음 과제로 */
function pass(skipped = false) {
  if (!run || run.passed) return;
  run.passed = true;
  const c = run.course;
  if (skipped) run.skip = [...run.skip, run.i + 1];
  run.i += 1;
  saveProgress(c, run.i, run.skip);
  card().classList.add('passed');
  $('.lec-tutor-state', card()).textContent = skipped ? t('건너뜀') : t('했습니다 ✓');
  setTimeout(() => {
    card().classList.remove('passed');
    if (run?.course === c) beginStep();
  }, skipped ? 200 : 900);
}

// ── 과제 카드 ───────────────────────────────────────────

/** 카드를 문서 칸의 오른쪽 아래에 — 터미널·상태줄을 가리지 않게 */
function place() {
  const el = card();
  const r = $('#lec-panes')?.getBoundingClientRect();
  if (el.hidden || !r || !r.width) return;
  el.style.right = `${Math.max(8, Math.round(window.innerWidth - r.right + 14))}px`;
  el.style.bottom = `${Math.max(8, Math.round(window.innerHeight - r.bottom + 14))}px`;
}

function drawCard() {
  const el = card();
  if (!run) {
    el.hidden = true;
    return;
  }
  requestAnimationFrame(place);
  const c = run.course;
  const step = c.steps[run.i];
  el.hidden = false;
  el.classList.toggle('folded', !!run.folded);
  if (!step) {   // 다 했다
    const next = nextCourse(courses, finished, c);   // 추천 길 → 같은 묶음 → 아무 과정 (D244)
    setHtml(el, html`<div class="lec-tutor-top"><b>${c.title}</b><span class="tb-spacer"></span>
        <button type="button" class="icon-btn small" data-act="stop" title="${t('닫기')}"><svg><use href="#i-close"/></svg></button></div>
      <p class="lec-tutor-text">${t('과정을 마쳤습니다.')}${run.skip.length ? ` ${t('건너뛴 과제 {n}개는 과정 창에서 처음부터 다시 할 수 있습니다.', { n: run.skip.length })}` : ''}</p>
      ${c.manual ? html`<p class="lec-tutor-more">${t('자세한 것은 설명서')} <a href="#" data-act="manual">${t('{page} 장', { page: c.manual })}</a></p>` : ''}
      <div class="lec-tutor-acts"><button type="button" data-act="list">${t('과정 목록')}</button>
        ${next ? html`<button type="button" class="primary" data-act="next" data-id="${next.id}">${t('다음 과정: {name}', { name: next.title })}</button>` : ''}</div>`);
    return;
  }
  const head = step.section;
  setHtml(el, html`<div class="lec-tutor-top">
      <b>${c.title}</b><span class="lec-tutor-n">${t('{a}/{b}', { a: run.i + 1, b: c.steps.length })}</span><span class="tb-spacer"></span>
      <button type="button" class="icon-btn small" data-act="fold" title="${run.folded ? t('펼치기') : t('접기')}"><svg><use href="${run.folded ? '#i-up' : '#i-down'}"/></svg></button>
      <button type="button" class="icon-btn small" data-act="stop" title="${t('그만두기 — 진도는 남습니다')}"><svg><use href="#i-close"/></svg></button></div>
    <div class="lec-tutor-bar"><i style="width:${Math.round((run.i / c.steps.length) * 100)}%"></i></div>
    ${head ? html`<div class="lec-tutor-sec">${head}</div>` : ''}
    <p class="lec-tutor-text">${inline(step.text)}</p>
    ${step.put ? html`<p class="lec-tutor-put"><button type="button" class="primary" data-act="put" title="${t('터미널에 요청 글을 넣습니다 (Enter 는 누르지 않음)')}">${t('요청 넣기')}</button> <span>${step.put}</span></p>` : ''}
    <p class="lec-tutor-hint" hidden>${inline(step.hint)}</p>
    <p class="lec-tutor-state" role="status"></p>
    <div class="lec-tutor-acts">
      ${step.hint ? html`<button type="button" data-act="hint">${t('힌트')}</button>` : ''}
      ${step.show ? html`<button type="button" data-act="show">${t('보여 줘')}</button>` : ''}
      <button type="button" data-act="ask" title="${t('지금 과제를 붙여 AI 도구에 묻습니다 — 터미널에 요청 글을 넣습니다')}">${t('막혔어요')}</button>
      <span class="tb-spacer"></span>
      ${step.checks.length ? html`<button type="button" class="text-btn" data-act="skip">${t('건너뛰기')}</button>` : html`<button type="button" class="primary" data-act="did">${t('했어요')}</button>`}
    </div>`);
}

/** 연습 폴더가 아닌 탭에 있을 때 — 카드가 기다린다 */
function drawWaiting() {
  const el = card();
  if (!run || el.hidden) return;
  const away = !onPracticeTab();
  el.classList.toggle('away', away);
  const state = $('.lec-tutor-state', el);
  if (state && !run.passed) {
    if (away) setHtml(state, html`${t('연습 폴더의 탭에서 이어 합니다')} <a href="#" data-act="back">${t('연습 폴더로')}</a>`);
    else if (state.dataset.away) state.textContent = '';
    state.dataset.away = away ? '1' : '';
  }
}

function showTarget(sel) {
  const el = $$(sel).find(visible);
  if (!el) {
    toast(t('지금 화면에는 그곳이 보이지 않습니다 — 힌트를 보세요'), 'error');
    return;
  }
  el.scrollIntoView?.({ block: 'nearest' });
  el.classList.remove('lec-tutor-flash');
  void el.offsetWidth;   // 다시 깜빡이게
  el.classList.add('lec-tutor-flash');
  setTimeout(() => el.classList.remove('lec-tutor-flash'), 2600);
}

function stuckPrompt() {
  const c = run.course;
  const step = c.steps[run.i];
  return `${askPrompt()} ${t("따라 해 보기의 '{course}' 과정 {n}번째 과제에서 막혔어요 — 과제: {text}", { course: c.title, n: run.i + 1, text: step.text.replace(/\*\*/g, '') })}`;
}

async function cardClick(e) {
  const btn = e.target.closest('[data-act]');
  if (!btn || !run) return;
  e.preventDefault();
  const step = run.course.steps[run.i];
  switch (btn.dataset.act) {
    case 'stop': run = null; drawCard(); break;
    case 'fold': run.folded = !run.folded; drawCard(); break;
    case 'hint': $('.lec-tutor-hint', card()).hidden = false; break;
    case 'show': showTarget(step.show); break;
    case 'put':
      if (blockedReadOnly(S.tab)) return;
      emit('term-paste', step.put);
      break;
    case 'ask':
      if (blockedReadOnly(S.tab)) return;
      emit('term-paste', stuckPrompt());
      break;
    case 'skip': pass(true); break;
    case 'did': pass(); break;
    case 'back': {
      const tab = practiceTab();
      if (tab) await selectTab(tab);
      else if (practice.dir) await openFolder(practice.dir);
      break;
    }
    case 'list': run = null; drawCard(); openTutor(); break;
    case 'next': startCourse(btn.dataset.id); break;
    case 'manual': emit('manual-page', run.course.manual); break;
    default: break;
  }
}

// ── 듣기 ────────────────────────────────────────────────

function listen(event, data) {
  if (!run || run.passed || !onPracticeTab()) return;
  if (event === 'term-paste' || event === 'term-paste-stay') {
    const text = typeof data === 'string' ? data : data?.text ?? '';
    run.pastes.push({ text, n: typeof data === 'object' && data ? data.n ?? null : null });
  } else if (event === 'saved' && data?.p === S.tab?.id) {
    run.saved.push(data.path);
  }
  run.events.set(event, (run.events.get(event) || 0) + 1);
  schedule();
}

// ── 다른 곳에서 들어오기 (D244) ─────────────────────────

/** 과정 하나로 바로 — 설명서 쪽 끝의 '이 쪽 따라 해 보기' · 가이드의 상태줄. 연습 폴더가 없으면 과정 창에서 만들 자리를 묻는다 */
async function openCourse(id) {
  await openTutor();
  if (typeof id === 'string' && !box().hidden && courses?.some((c) => c.id === id)) await startCourse(id);
}

let guideCourse = null;   // 지금 보는 예제 가이드에 맞는 과정

/** 예제 가이드를 볼 때 상태줄의 '따라 해 보기: 과정' — 가이드 창(독립창)에서도 보이고, 누르면 메인 창에 맡긴다 */
async function drawGuideButton() {
  const btn = $('#lec-st-tutor');
  if (!btn) return;
  if (!practiceKnown && S.view?.type === 'doc' && guideNumber(S.view.path)) {   // 연습 폴더에도 예제의 가이드가 있다 — 그 자리를 한 번 받는다
    practiceKnown = true;
    try {
      practice = await getJSON('/api/practice');
    } catch { /* 연습 폴더를 모르면 예제 프로젝트에서만 */ }
  }
  const here = () => (S.view?.type === 'doc' && S.tab && ((S.samples && samePath(S.tab.root, S.samples)) || (practice.dir && samePath(S.tab.root, practice.dir))) ? guideNumber(S.view.path) : '');
  const n = here();
  let found = null;
  if (n) {
    try {
      found = (await loadCourses()).find((c) => c.guides.includes(n)) || null;
    } catch { /* 과정 목록을 받지 못하면 단추가 없다 */ }
  }
  if (here() !== n) return;   // 받는 사이에 다른 문서로 — 그 문서의 것이 그린다
  guideCourse = found;
  btn.hidden = !found;
  if (found) $('span', btn).textContent = t('따라 해 보기: {name}', { name: found.title });
}

async function guideClick() {
  const c = guideCourse;
  if (!c) return;
  if (!solo) {
    openCourse(c.id);
    return;
  }
  try {
    const r = await postJSON('/api/window-send', { to: '', type: 'tutor', path: c.id });
    toast(r.ok ? t('메인 창에서 따라 해 보기를 엽니다') : t('메인 창이 없어 열지 못했습니다'), r.ok ? '' : 'error');
  } catch (e) {
    toast(t('메인 창으로 보내지 못했습니다: {error}', { error: e.message }), 'error');
  }
}

export function initTutor() {
  on('rendered', (pane) => { if (pane === S.pane) drawGuideButton(); });
  on('view', drawGuideButton);
  on('tab', drawGuideButton);
  $('#lec-st-tutor')?.addEventListener('click', guideClick);
  if (solo) return;   // 과정은 메인 창에서 (연습 폴더는 메인 창의 탭이다)
  onAny(listen);
  on('tutor', (id) => openCourse(id));
  on('tab', () => schedule(50));
  on('term-panel', () => requestAnimationFrame(place));
  new ResizeObserver(() => requestAnimationFrame(place)).observe($('#lec-panes'));   // 목차·터미널·사이드바가 열리고 닫혀도
  document.addEventListener('keydown', (e) => {
    if (!run || run.passed || e.repeat) return;
    if (e.target.closest?.('#lec-tutor-card')) return;
    run.keys.push(keyName(e));
    schedule(250);
  }, true);
  document.addEventListener('click', (e) => {
    if (!run || run.passed || !(e.target instanceof Element) || e.target.closest('#lec-tutor-card')) return;
    run.clicks.push(e.target);
    schedule(250);
  }, true);
  tickTimer = setInterval(() => { if (run && !run.passed) evaluate(); }, 1200);
  card().addEventListener('click', cardClick);
  // 과정 창
  box().addEventListener('click', (e) => {
    if (e.target === box()) closeTutor();
    const btn = e.target.closest('[data-act]');
    const li = e.target.closest('li[data-id]');
    if (!btn) return;
    const c = li && courses.find((x) => x.id === li.dataset.id);
    if (btn.dataset.act === 'path' && btn.dataset.id) startCourse(btn.dataset.id);   // 추천 길 (D244)
    else if (btn.dataset.act === 'go' && c) startCourse(c.id);
    else if (btn.dataset.act === 'again' && c) startCourse(c.id, { again: true });
    else if (btn.dataset.act === 'reset' && c) resetCourse(c);
  });
  box().addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      e.stopPropagation();
      closeTutor();
    }
  });
  $('#lec-tutor-close').addEventListener('click', closeTutor);
  $('#lec-tutor-create').addEventListener('click', makePractice);
  $('#lec-tutor-choose').addEventListener('click', chooseParent);
  $('#lec-tutor-name').addEventListener('keydown', (e) => { if (e.key === 'Enter') makePractice(); });
}

/** 시험용 — 지금 과정과 과제 (없으면 null) */
export const tutorNow = () => (run ? { course: run.course.id, i: run.i, n: run.course.steps.length, passed: run.passed } : null);
export const tutorTick = () => tickTimer;
