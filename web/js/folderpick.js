// 원격 모드의 폴더 열기 창 (D234): 집 PC 에서 원격으로 열 수 있는 폴더(원격 설정 remote_roots·메인 폴더 안)를 둘러보고 고른다.
// 경로 칸과 ▾ (최근에 연 폴더 — /api/recent, 원격에서 열 수 있는 것만), 위 폴더, 하위 폴더 목록 (GET /api/remote/folders — 트리처럼 숨김·링크·
// 제외 폴더는 빼고), 새 폴더 (POST /api/remote/folders/new — 지금 폴더 안에 이름을 정한 폴더 하나, 덮어쓰지 않음 — 만든 뒤 그 폴더로 간다).
// 폴더를 누르면 그 안으로, '열기' 는 지금 폴더를 고른다 (프로젝트 탭으로 여는 것은 tabs.chooseAndOpen). 창(WebView2)은 Windows 의 폴더 대화상자.

import { S } from './store.js';
import { getJSON, postJSON } from './api.js';
import { html, setHtml } from './html.js';
import { folderIcon } from './icons.js';
import { $ } from './util.js';
import { t } from './i18n.js';

const RECENT = 12;   // ▾ 의 최근 폴더 수

/** @type {((path: string | null) => void) | null} */
let done = null;     // 고른 경로를 받을 곳 (pickFolder 의 Promise)
/** @type {{ path: string, parent: string | null, dirs: { name: string, path: string, open?: boolean }[], truncated: boolean } | null} */
let cur = null;      // 지금 보이는 폴더 — path 가 '' 면 열 수 있는 곳들
let seq = 0;         // 늦게 온 응답은 버린다

const box = () => $('#lec-fpick');
const input = () => /** @type {HTMLInputElement} */ ($('#lec-fpick-input'));
const list = () => $('#lec-fpick-list');
const drop = () => $('#lec-fpick-drop');
const newRow = () => $('#lec-fpick-new');
const nameInput = () => /** @type {HTMLInputElement} */ ($('#lec-fpick-name'));
const rows = (/** @type {Element} */ where) => /** @type {HTMLElement[]} */ ([...where.querySelectorAll('button[data-path]')]);
const same = (a, b) => a.replace(/[\\/]+$/, '').toLowerCase() === b.replace(/[\\/]+$/, '').toLowerCase();

function setMsg(text, bad = false) {
  const p = $('#lec-fpick-msg');
  p.hidden = !text;
  p.textContent = text;
  p.classList.toggle('bad', bad);
}

/** 원격 모드의 '폴더 열기' — 고른 폴더의 전체 경로, 취소하면 null */
export function pickFolder() {
  done?.(null);
  /** @type {Promise<string | null>} */
  const picked = new Promise((resolve) => { done = resolve; });
  cur = null;
  box().hidden = false;
  showNew(false);
  hideDrop();
  setMsg('');
  input().value = '';
  setHtml(list(), html`<li class="fpick-note">${t('읽는 중…')}</li>`);
  start();
  return picked;
}

/** 처음 자리: 지금 프로젝트의 위 폴더 (그 프로젝트를 골라 둔다 — 옆 프로젝트가 보이게). 위가 열 수 있는 곳 밖이면 그 프로젝트 안,
 *  탭이 없으면 열 수 있는 곳들 (하나뿐이면 그 안) */
async function start() {
  const root = S.tab?.root;
  if (root) {   // 예제 탭은 열 수 있는 곳 밖이라 열 수 있는 곳들에서
    try {
      const here = await getJSON(`/api/remote/folders?path=${encodeURIComponent(root)}`);
      if (here.parent && await go(here.parent, { select: root })) return;
      if (await go(root)) return;
    } catch { /* 열 수 있는 곳 밖의 탭 (실행할 때 준 폴더가 바뀜 등) — 열 수 있는 곳들에서 */ }
  }
  if (await go('') && cur?.dirs.length === 1) await go(cur.dirs[0].path);
}

/** path 의 하위 폴더를 보인다 ('' 는 열 수 있는 곳들). select: 그 경로의 줄에 초점. 됐으면 true */
async function go(path, { select = '', focus = true } = {}) {
  const my = ++seq;
  let r;
  try {
    r = await getJSON(`/api/remote/folders?path=${encodeURIComponent(path)}`);
  } catch (e) {
    if (my === seq && done) {
      setMsg(e.message, true);
      if (cur) input().value = cur.path;
    }
    return false;
  }
  if (my !== seq || !done) return false;
  cur = r;
  setMsg('');
  draw(select, focus);
  return true;
}

function draw(select, focus) {
  input().value = cur.path;
  input().scrollLeft = input().scrollWidth;   // 긴 경로는 끝(지금 폴더 이름)이 보이게
  $('#lec-fpick-up').toggleAttribute('disabled', cur.parent === null);
  $('#lec-fpick-open').toggleAttribute('disabled', !cur.path);
  $('#lec-fpick-newbtn').toggleAttribute('disabled', !cur.path);
  if (!cur.path) showNew(false);
  const top = !cur.path;
  const items = cur.dirs.map((d) => html`<li><button type="button" class="fpick-row" data-path="${d.path}" title="${d.path}">${folderIcon()}<span class="fpick-name">${d.name}</span>${d.open ? html`<small class="fpick-tag">${t('열림')}</small>` : ''}</button></li>`);
  const note = top
    ? (cur.dirs.length ? t('열 수 있는 곳 — 원격 설정의 메인 폴더와 remote_roots') : t('원격에서 열 수 있는 폴더가 없습니다 — 집 PC 의 원격 설정 파일에서 remote_roots 에 폴더를 적으세요'))
    : (cur.dirs.length ? '' : t('하위 폴더가 없습니다 — 열기를 누르면 이 폴더를 열고, 새 폴더로 안에 만듭니다'));
  setHtml(list(), [
    note ? html`<li class="fpick-note">${note}</li>` : '',
    items,
    cur.truncated ? html`<li class="fpick-note">${t('앞의 {n}개만 보입니다 — 경로 칸에 이어서 적으세요', { n: cur.dirs.length })}</li>` : '',
  ]);
  if (!focus) return;
  const all = rows(list());
  const pick = all.find((b) => select && same(b.dataset.path, select)) || all[0];
  if (pick) {
    pick.focus();
    pick.scrollIntoView({ block: 'nearest' });
  } else ($('#lec-fpick-open').hasAttribute('disabled') ? $('#lec-fpick-cancel') : $('#lec-fpick-open')).focus();
}

function finish(path) {
  const give = done;
  done = null;
  box().hidden = true;
  hideDrop();
  give?.(path);
}

export function closeFolderPick() {
  if (box().hidden) return false;
  finish(null);
  return true;
}

/** '열기' — 경로 칸을 고쳐 적었으면 먼저 그리로 가 본다 (열 수 있는 곳인지 서버가 본다) */
async function submit() {
  const typed = input().value.trim().replace(/^"|"$/g, '');
  if (typed && (!cur || !same(typed, cur.path))) {
    if (!await go(typed, { focus: false })) return;
  }
  if (cur?.path) finish(cur.path);
}

const up = () => { if (cur && cur.parent !== null) go(cur.parent, { select: cur.path }); };

// ▾ — 최근에 연 폴더 (원격에서 열 수 있는 것만 — 서버가 거른다)
async function showDrop() {
  let recent = [];
  try {
    recent = (await getJSON('/api/recent')).recent || [];
  } catch { /* 목록 없이 */ }
  if (!done) return;
  const open = new Set(S.tabs.map((tb) => tb.root.toLowerCase()));
  setHtml(drop(), recent.length
    ? recent.slice(0, RECENT).map((p) => html`<li><button type="button" data-path="${p}" title="${p}">${folderIcon()}<span class="fpick-name">${p.split(/[\\/]/).filter(Boolean).pop() || p}</span><small>${p}</small>${open.has(p.toLowerCase()) ? html`<small class="fpick-tag">${t('열림')}</small>` : ''}</button></li>`)
    : html`<li class="fpick-note">${t('최근 연 폴더가 없습니다')}</li>`);
  drop().hidden = false;
  $('#lec-fpick-recent').setAttribute('aria-expanded', 'true');
  rows(drop())[0]?.focus();
}

function hideDrop() {
  if (drop().hidden) return false;
  drop().hidden = true;
  $('#lec-fpick-recent').setAttribute('aria-expanded', 'false');
  return true;
}

// 새 폴더 — 지금 폴더 안에 (이름을 정할 때만 하나, 덮어쓰지 않음)
function showNew(on) {
  newRow().hidden = !on;
  if (!on) return;
  nameInput().value = '';
  nameInput().focus();
}

async function make() {
  const name = nameInput().value.trim();
  if (!cur?.path || !name) {
    nameInput().focus();
    return;
  }
  let r;
  try {
    r = await postJSON('/api/remote/folders/new', { parent: cur.path, name });
  } catch (e) {
    setMsg(e.message, true);
    nameInput().focus();
    return;
  }
  showNew(false);
  if (await go(r.path, { focus: false })) {
    setMsg(t('새 폴더를 만들었습니다 — 열기를 누르면 이 폴더를 프로젝트로 엽니다'));
    $('#lec-fpick-open').focus();
  }
}

/** 목록 안의 ↑·↓·Home·End — 줄 사이를 옮긴다 */
function moveIn(where, e) {
  const all = rows(where);
  const i = all.indexOf(/** @type {HTMLElement} */ (document.activeElement));
  const to = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: all.length - 1 }[e.key];
  if (to === undefined || !all.length) return false;
  if (e.key === 'ArrowUp' && i <= 0 && where === drop()) {
    hideDrop();
    input().focus();
    return true;
  }
  all[Math.max(0, Math.min(all.length - 1, to))].focus();
  return true;
}

export function initFolderPick() {
  box().addEventListener('mousedown', (e) => { if (e.target === box()) closeFolderPick(); });
  box().addEventListener('keydown', (e) => {
    const typing = /** @type {HTMLElement} */ (e.target).matches('input');
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      if (hideDrop()) input().focus();
      else if (!newRow().hidden) {
        showNew(false);
        $('#lec-fpick-newbtn').focus();
      } else closeFolderPick();
    } else if ((e.key === 'Backspace' && !typing && !e.altKey && !e.ctrlKey) || (e.altKey && e.key === 'ArrowUp')) {
      e.preventDefault();   // 위 폴더 — 경로 칸·이름 칸에서 글을 지우는 Backspace 는 그대로
      up();
    }
  });
  list().addEventListener('click', (e) => {
    const b = /** @type {HTMLElement} */ (e.target).closest('button[data-path]');
    if (b) go(b.dataset.path);
  });
  list().addEventListener('keydown', (e) => {
    if (!e.altKey && moveIn(list(), e)) e.preventDefault();
    else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      up();
    } else if (e.key === 'ArrowRight') {
      const b = /** @type {HTMLElement} */ (e.target).closest('button[data-path]');
      if (b) {
        e.preventDefault();
        go(b.dataset.path);
      }
    }
  });
  drop().addEventListener('click', (e) => {
    const b = /** @type {HTMLElement} */ (e.target).closest('button[data-path]');
    if (!b) return;
    hideDrop();
    go(b.dataset.path);
  });
  drop().addEventListener('keydown', (e) => { if (moveIn(drop(), e)) e.preventDefault(); });
  input().addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      const typed = input().value.trim().replace(/^"|"$/g, '');
      if (!typed || (cur && same(typed, cur.path))) submit();
      else go(typed);
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      showDrop();
    }
  });
  input().addEventListener('input', () => setMsg(''));
  $('#lec-fpick-recent').addEventListener('click', () => (hideDrop() ? input().focus() : showDrop()));
  $('#lec-fpick-up').addEventListener('click', up);
  $('#lec-fpick-open').addEventListener('click', submit);
  $('#lec-fpick-cancel').addEventListener('click', closeFolderPick);
  $('#lec-fpick-newbtn').addEventListener('click', () => showNew(newRow().hidden));
  $('#lec-fpick-make').addEventListener('click', make);
  nameInput().addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      make();
    }
  });
  nameInput().addEventListener('input', () => setMsg(''));
  // ▾ 목록 밖을 누르면 접는다
  box().addEventListener('mousedown', (e) => {
    const el = /** @type {HTMLElement} */ (e.target);
    if (!drop().hidden && !el.closest('#lec-fpick-drop, #lec-fpick-recent')) hideDrop();
  });
}
