// 보기 전용 화면의 막대·목록·메뉴·키 (D269 — 원격 모드의 /view). 화면인지와 기억은 viewmode.js, 막는 것은 서버(server.py 의 VIEW_READS)가 한다.
//
// 위 한 줄(목록·뒤로·앞으로·제목·찾기·목차·글자·⋯)과 아래 한 줄(경로·읽은 정도·고친 시각)뿐이고, 툴바·탭 막대·문서 탭 줄·상태줄은 감춘다 (app.css 의 .lec-viewing).
// 브라우저의 뒤로가기도 문서 사이를 오간다: 휴대폰에서는 그 단추가 '뒤로' 이고, 그대로 두면 Lectern 을 떠난다. 뒤로 기록(nav.js)의 칸마다 브라우저 기록을
// 하나씩 만들어 짝을 짓고(vid), 위쪽 단추도 브라우저 기록을 움직인다 — 어느 쪽으로 가도 둘이 어긋나지 않게.

import { S, on } from './store.js';
import { showMenu, hideMenu, closeLightbox } from './ui.js';
import { closeChart } from './quickchart.js';
import { selectTab } from './tabs.js';
import { navigate, goToEntry } from './nav.js';
import { openFind, closeFind } from './find.js';
import { focusFilter } from './tree.js';
import { step, resetText, textScale } from './textsize.js';
import { narrowWindow, updateTocVisibility } from './toc.js';
import { presenting, startPresent, stopPresent } from './present.js';
import { wantView, keepPlaceOf } from './viewmode.js';
import { html, setHtml } from './html.js';
import { $, basename, copyText, debounce, formatDateTime, toast } from './util.js';
import { t } from './i18n.js';

const root = document.documentElement;
/** 이 폭 아래(휴대폰)는 목록이 문서 위로 열린다 — app.css 의 기준과 같게 */
const small = matchMedia('(max-width: 760px)');
const bar = () => $('#lec-viewbar');
const foot = () => $('#lec-viewfoot');
/** @type {{ toggleSidebar: () => Promise<void>, toggleToc: () => Promise<void> }} */
let app;

const icon = (name) => html`<svg aria-hidden="true"><use href="#i-${name}"/></svg>`;

function build() {
  const head = document.createElement('header');
  head.id = 'lec-viewbar';
  setHtml(head, html`<button type="button" data-act="list" title="${t('문서 목록 보이기/숨기기 (Ctrl+B)')}" aria-label="${t('문서 목록')}">${icon('sidebar')}</button>
    <button type="button" data-act="back" title="${t('뒤로 (Alt+←)')}" aria-label="${t('뒤로')}" disabled>${icon('back')}</button>
    <button type="button" data-act="forward" title="${t('앞으로 (Alt+→)')}" aria-label="${t('앞으로')}" disabled>${icon('forward')}</button>
    <span class="vb-title"></span>
    <button type="button" data-act="find" title="${t('문서에서 찾기 (Ctrl+F)')}" aria-label="${t('문서에서 찾기')}">${icon('search')}</button>
    <button type="button" data-act="toc" title="${t('목차 보이기/숨기기 (Alt+O)')}" aria-label="${t('목차')}">${icon('toc')}</button>
    <button type="button" data-act="size" class="vb-size" title="${t('글자 크기')}" aria-label="${t('글자 크기')}" aria-haspopup="menu">${t('가')}</button>
    <button type="button" data-act="more" class="vb-more" title="${t('더 보기')}" aria-label="${t('더 보기')}" aria-haspopup="menu">⋯</button>`);
  const under = document.createElement('footer');
  under.id = 'lec-viewfoot';
  setHtml(under, html`<span class="vf-path"></span><span class="vf-bar" aria-hidden="true"><i></i></span><span class="vf-pct" title="${t('읽은 정도')}"></span><span class="vf-when"></span>`);
  $('#lec-app').prepend(head);
  $('#lec-app').append(under);
  const back = document.createElement('div');   // 휴대폰: 목록 바깥을 누르면 닫힌다
  back.id = 'lec-viewshade';
  $('#lec-main').append(back);
}

// ---- 막대의 글 -----------------------------------------------------------------

/** 지금 화면의 이름 — 문서 제목, 자료·코드는 파일 이름, 폴더 개요는 폴더 이름 */
function titleNow() {
  const v = S.view;
  if (!S.tab || !v) return S.tab?.name || 'Lectern';
  if (v.type === 'overview') return v.path ? basename(v.path) : S.name;
  return S.fileMap.get(v.path)?.title || basename(v.path);
}

const listShown = () => (small.matches ? root.classList.contains('view-list-on') : S.config.sidebar_visible !== false);

function refresh() {
  const title = titleNow();
  const el = $('.vb-title', bar());
  el.textContent = title;
  el.title = title;
  const press = (act, on2) => {
    const b = $(`[data-act="${act}"]`, bar());
    b.setAttribute('aria-pressed', String(on2));
    b.classList.toggle('on', on2);
  };
  press('list', listShown());
  press('toc', !root.classList.contains('toc-off'));
  $('[data-act="back"]', bar()).disabled = depth() <= 0;
  $('[data-act="forward"]', bar()).disabled = depth() >= deepest;
  const v = S.view;
  const file = v && v.type !== 'overview' ? S.fileMap.get(v.path) : null;
  $('.vf-path', foot()).textContent = v && S.tab ? (v.path || S.name) : '';
  $('.vf-when', foot()).textContent = file?.mtime ? t('수정 {when}', { when: formatDateTime(file.mtime) }) : '';
  progress();
}

/** 읽은 정도 — 문서 끝이 화면에 들어오면 100% */
function progress() {
  const sc = S.pane?.scroller;
  const v = S.view;
  const shown = !!sc && !!v && v.type !== 'overview';
  for (const sel of ['.vf-bar', '.vf-pct']) $(sel, foot()).hidden = !shown;
  if (!shown) return;
  const room = sc.scrollHeight - sc.clientHeight;
  const pct = room > 1 ? Math.min(100, Math.round((sc.scrollTop / room) * 100)) : 100;
  $('.vf-bar i', foot()).style.width = `${pct}%`;
  $('.vf-pct', foot()).textContent = `${pct}%`;
}

// ---- 목록과 목차 ---------------------------------------------------------------

function closeList() {
  if (!root.classList.contains('view-list-on')) return false;
  root.classList.remove('view-list-on');
  refresh();
  return true;
}

function closeToc() {
  if (!narrowWindow.matches || !root.classList.contains('toc-narrow-on')) return false;
  root.classList.remove('toc-narrow-on');
  updateTocVisibility();
  refresh();
  return true;
}

async function toggleList() {
  if (small.matches) {
    closeToc();
    root.classList.toggle('view-list-on');
  } else await app.toggleSidebar();
  refresh();
}

async function toggleToc() {
  closeList();
  await app.toggleToc();
  refresh();
}

/** 문서·자료면 그 안에서 찾고, 폴더 개요면 목록의 거르기 칸으로 */
async function find() {
  if (S.view?.type === 'doc' || S.view?.type === 'code') {
    closeList();
    openFind();
    return;
  }
  if (!listShown()) await toggleList();
  focusFilter();
}

// ---- 메뉴 ----------------------------------------------------------------------

/** 글자 크기 항목 — 누를 때마다 메뉴를 다시 열어 이어서 누를 수 있게. 키는 넓은 화면에만 적는다 (휴대폰에는 없다) */
function sizeItems(again) {
  const key = (k) => (small.matches ? '' : k);
  const change = (run) => () => { run(); setTimeout(again); };
  return [
    { header: t('글자 크기 {n}%', { n: Math.round(textScale() * 100) }) },
    { label: t('크게'), hint: key('Ctrl+='), action: change(() => step(1)) },
    { label: t('작게'), hint: key('Ctrl+-'), action: change(() => step(-1)) },
    { label: t('처음 크기로'), hint: key('Ctrl+0'), action: change(resetText) },
  ];
}

function menuUnder(act, items) {
  const r = $(`[data-act="${act}"]`, bar()).getBoundingClientRect();
  showMenu(r.right - 220, r.bottom + 4, items);
}

const sizeMenu = () => menuUnder('size', sizeItems(sizeMenu));

/** 같은 이름의 프로젝트는 위 폴더 이름을 붙인다 */
function projectLabel(tab) {
  if (S.tabs.filter((x) => x.name.toLowerCase() === tab.name.toLowerCase()).length < 2) return tab.name;
  const parts = tab.root.replace(/\\/g, '/').replace(/\/+$/, '').split('/');
  return parts.length > 1 ? `${tab.name} (${parts[parts.length - 2]})` : tab.name;
}

function moreMenu() {
  /** @type {MenuItem[]} */
  const items = [{ header: t('프로젝트') }, ...S.tabs.map((tab) => ({ label: projectLabel(tab), current: tab === S.tab, action: () => goProject(tab) }))];
  if (S.pane?.view.classList.contains('lec-deck')) items.push('-', { label: t('발표'), hint: small.matches ? '' : 'Shift+F5', tip: t('지금 보는 장부터 창 전체에 한 장씩'), action: () => startPresent() });
  if (small.matches) items.push('-', ...sizeItems(moreMenu));   // 좁은 화면에는 '가' 단추가 없다
  items.push('-', { header: S.remote?.host ? t('보기 전용 — {host}', { host: S.remote.host }) : t('보기 전용') },
    { label: t('모든 기능으로 돌아가기'), tip: t('편집·메모·터미널까지 쓰는 원래 화면으로 — 이 브라우저는 다음에도 그 화면으로 엽니다'), action: leave },
    { label: t('로그아웃'), tip: t('Cloudflare Access 에서 나갑니다 — 공용 PC 에서는 끝낼 때 누르세요'), action: () => { location.href = '/cdn-cgi/access/logout'; } });
  menuUnder('more', items);
}

async function goProject(tab) {
  if (tab === S.tab) return;
  closeFind();
  await selectTab(tab, { tell: false });
}

function leave() {
  keepPlace();
  wantView(false);
  location.href = '/';
}

/** 우클릭: 복사만. 손가락으로 길게 누른 것은 브라우저의 글 고르기에 맡긴다 */
function onContextMenu(e, x = e.clientX, y = e.clientY) {
  const el = /** @type {Element} */ (e.target);
  if (el.closest?.('input, textarea, #lec-menu, #lec-submenu')) return;
  e.stopImmediatePropagation();
  if (/** @type {PointerEvent} */ (e).pointerType === 'touch') return;
  e.preventDefault();
  const inFrame = el.ownerDocument !== document;
  if (!inFrame && !el.closest?.('#lec-panes')) return;
  const picked = el.ownerDocument.getSelection()?.toString() || '';
  const block = el.closest?.('td, th, li, p, h1, h2, h3, h4, h5, h6, pre, blockquote, figcaption, .cv-line');
  const text = picked.trim() ? picked : /** @type {HTMLElement} */ (block)?.innerText || '';
  if (!text.trim()) return;
  showMenu(x, y, [{ label: picked.trim() ? t('복사') : t('여기의 글 복사'), hint: picked.trim() ? 'Ctrl+C' : '',
    action: async () => { toast(await copyText(text) ? t('복사했습니다') : t('복사하지 못했습니다')); } }]);
}

// ---- 키 ------------------------------------------------------------------------

/** 위에 열어 둔 것부터 하나 닫는다 — 크게 본 그림, 메뉴, 찾기, 목록·목차 (Esc 와 휴대폰의 뒤로 단추). 닫은 것이 있으면 true */
const closeTop = () => !!(closeChart() || closeLightbox() || hideMenu() || closeFind() || closeList() || closeToc());

/** 보기 전용 화면의 키 — 앱의 단축키 가운데 읽는 것만. 나머지는 브라우저에 맡긴다 (Ctrl+C·Ctrl+P·F5 …). 다뤘으면 true */
export function viewKey(e) {
  const mod = e.ctrlKey || e.metaKey;
  const key = e.key.toLowerCase();
  if (e.key === 'Escape' && !mod && !e.altKey) return closeTop();
  if (mod && !e.altKey && !e.shiftKey && key === 'f') find();
  else if (mod && !e.altKey && !e.shiftKey && key === 'b') toggleList();
  else if (mod && !e.altKey && !e.shiftKey && (e.key === '=' || e.key === '+')) step(1);
  else if (mod && !e.altKey && !e.shiftKey && e.key === '-') step(-1);
  else if (mod && !e.altKey && !e.shiftKey && e.key === '0') resetText();
  else if (e.altKey && !mod && !e.shiftKey && e.code === 'KeyO') toggleToc();
  else if (e.altKey && !mod && !e.shiftKey && e.key === 'ArrowLeft') history.back();
  else if (e.altKey && !mod && !e.shiftKey && e.key === 'ArrowRight') history.forward();
  else if (e.key === 'F5' && e.shiftKey && !mod && !e.altKey) startPresent();
  else return false;
  return true;
}

/** 목록·문서 칸이 스스로 받는 키 가운데 고치거나 보내는 것 (F2 이름 바꾸기, Shift+→ 터미널로) — 그 전에 막는다 */
function onKeyFirst(e) {
  if (presenting()) return;
  const el = /** @type {Element} */ (e.target);
  if (el.closest?.('input, textarea')) return;
  if (e.key === 'F2' || e.key === 'Delete' || (e.shiftKey && /^Arrow(Left|Right)$/.test(e.key) && el.closest?.('#lec-sidebar'))) e.stopPropagation();
}

// ---- 뒤로 기록과 브라우저 기록 ---------------------------------------------------

let ids = 0;
let deepest = 0;      // 앞으로 갈 수 있는 끝 (브라우저 기록의 깊이)
let started = false;
let arriving = false;   // 브라우저 기록을 따라가는 중 — 그동안 바뀌는 화면은 새 칸이 아니다
/** @type {any} */
let wanted = null;
const run = Math.random().toString(36).slice(2);   // 이 페이지를 연 것마다 — F5 전의 칸은 기록에 없다

const depth = () => Number(history.state?.depth) || 0;

/** 지금 화면의 칸을 브라우저 기록에 — 이미 그 칸이면 그대로 */
function record() {
  const cur = S.pane?.history[S.pane.hIndex];
  if (!S.tab || !cur || arriving) return;
  cur.vid ??= ++ids;
  const now = history.state;
  if (now?.run === run && now.vid === cur.vid && now.root === S.tab.root) return;
  const next = { run, vid: cur.vid, root: S.tab.root, type: cur.type, path: cur.path };
  if (!started) {
    started = true;
    deepest = depth();
    history.replaceState({ ...next, depth: depth() }, '');
  } else {
    deepest = depth() + 1;
    history.pushState({ ...next, depth: deepest }, '');
  }
}

/** 브라우저 기록의 칸(at)이 가리키는 화면으로 */
async function arrive(at) {
  const tab = S.tabs.find((x) => x.root === at.root);
  if (!tab) return;   // 그사이 닫힌 프로젝트
  if (tab !== S.tab) await selectTab(tab, { tell: false });
  const pane = tab.pane;
  const i = at.run === run ? pane.history.findIndex((h) => h.vid === at.vid) : -1;
  if (i >= 0) {
    if (i !== pane.hIndex) await goToEntry(i);
  } else if (pane.current?.type !== at.type || pane.current?.path !== at.path) await navigate({ type: at.type, path: at.path }, { restoreScroll: true });
  const cur = pane.history[pane.hIndex];
  if (cur && wanted === at) {   // 이 칸은 이제 이 화면이다 (F5 전의 칸, 합쳐진 칸)
    cur.vid ??= ++ids;
    history.replaceState({ ...at, run, vid: cur.vid }, '');
  }
}

async function onPop(e) {
  const at = e.state;
  const cur = S.pane?.history[S.pane.hIndex];
  if (!at?.root) return;
  if (at.run === run && at.root === S.tab?.root && at.vid === cur?.vid && !arriving) {
    refresh();
    return;
  }
  // 발표·그림·목록을 열어 둔 채 뒤로 — 그것부터 닫고 읽던 문서에 머문다 (휴대폰의 뒤로 단추)
  if (!arriving && (presenting() ? (stopPresent(), true) : closeTop())) {
    history.forward();
    return;
  }
  wanted = at;
  if (arriving) return;   // 잇따라 누른 것 — 아래가 마지막 것까지 간다
  arriving = true;
  try {
    let done = null;
    while (wanted !== done) {
      done = wanted;
      await arrive(done);
    }
  } finally {
    arriving = false;
    refresh();
  }
}

// ---- 읽던 자리 -----------------------------------------------------------------

function keepPlace() {
  const v = S.view;
  if (!S.tab || !v || !S.pane?.current) return;
  if (v.type === 'doc') keepPlaceOf(S.tab.root, v.path, S.pane.scroller.scrollTop);
  else keepPlaceOf(S.tab.root);
}

/** @param {{ toggleSidebar: () => Promise<void>, toggleToc: () => Promise<void> }} parts main.js 의 동작 */
export function initViewBar(parts) {
  app = parts;
  build();
  const acts = { list: toggleList, back: () => history.back(), forward: () => history.forward(), find, toc: toggleToc, size: sizeMenu, more: moreMenu };
  bar().addEventListener('click', (e) => { acts[e.target.closest('[data-act]')?.dataset.act]?.(); });
  $('#lec-viewshade').addEventListener('click', closeList);
  window.addEventListener('contextmenu', onContextMenu, true);
  on('view-menu', ({ event, x, y }) => onContextMenu(event, x, y));
  window.addEventListener('keydown', onKeyFirst, true);
  window.addEventListener('popstate', onPop);
  $('#lec-toc').addEventListener('click', (e) => { if (e.target.closest('a')) closeToc(); });   // 좁은 화면: 고르면 목차를 걷고 그 자리를 보인다

  const later = debounce(keepPlace, 500);
  on('view', (v) => {
    if (small.matches && (v?.type === 'doc' || v?.type === 'code')) root.classList.remove('view-list-on');
    record();
    refresh();
    later();
  });
  on('history', () => { record(); refresh(); });
  for (const ev of ['rendered', 'tree', 'pane', 'text-size', 'tabs']) on(ev, refresh);
  document.addEventListener('scroll', (e) => {
    if (e.target !== S.pane?.scroller) return;
    progress();
    later();
  }, { capture: true, passive: true });
  window.addEventListener('pagehide', keepPlace);
  document.addEventListener('visibilitychange', () => { if (document.hidden) keepPlace(); });   // 휴대폰은 화면을 떠날 때 pagehide 가 오지 않기도 한다
  for (const q of [small, narrowWindow]) q.addEventListener('change', () => { root.classList.remove('view-list-on'); refresh(); });
  window.addEventListener('resize', progress);
  refresh();
}
