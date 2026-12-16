// 확인 (D236): 읽고 납득한 문서를 '확인함' 으로 — 프로젝트의 .lectern/checked.md 에 그때 내용의 지문과 함께 (서버 lectern/checked.py).
// 물음(D235 — 모르는 곳)의 짝이다: AI 가 넓힌 것 가운데 사람이 따라온 곳. 문서가 바뀌면 '확인 뒤 바뀜' 으로 돌아간다
// (형광펜·물음 표시와 줄 끝 빈칸은 바뀜으로 보지 않는다).
//
// - 상태줄 '확인 전' · '✓ 확인함' · '확인 뒤 바뀜' (#lec-st-checked — 고칠 수 있는 프로젝트의 md 문서에서만). 누르면 메뉴 — 확인함으로·걷기.
// - 리서치 지도 막대의 '확인 m/n · 물음 k' (research.js 가 followOf 로 — 연결된 md 문서 가운데).
// - 쓰는 것은 사람이 누를 때만 (원칙 1 의 예외 — POST /api/checked). 읽기는 GET /api/checked (적힌 문서만 다시 읽어 지문을 맞춘다).

import { S, on, emit } from './store.js';
import { getJSON, postJSON } from './api.js';
import { showMenu } from './ui.js';
import { $, toast, isMd } from './util.js';
import { t } from './i18n.js';
import { asksOfPane } from './asks.js';

const timers = new WeakMap();

/** 탭의 확인 기록 {path, exists, items:[{path, at, state}]} — 아직 받지 않았으면 null */
export const checkedOf = (tab = S.tab) => tab?.checked ?? null;

/**
 * 문서 하나의 확인 — {state: ok | changed | missing, at} 또는 null (확인 전)
 * @param {string} path
 */
export function checkOf(path, tab = S.tab) {
  const it = checkedOf(tab)?.items?.find((x) => x.path === path);
  return it ? { state: it.state, at: it.at } : null;
}

async function load(tab) {
  if (!tab?.id) return;
  try {
    tab.checked = await getJSON(`/api/checked?p=${encodeURIComponent(tab.id)}`);
  } catch {
    tab.checked ||= { path: '', exists: false, items: [] };
  }
  emit('checked', tab);
}

function schedule(tab, ms = 300) {
  if (!tab) return;
  clearTimeout(timers.get(tab));
  timers.set(tab, setTimeout(() => load(tab), ms));
}

/**
 * 문서를 확인함으로 적거나(on) 걷는다 — 사람이 누를 때만
 * @param {string} path
 * @param {boolean} yes
 */
export async function setChecked(path, yes, tab = S.tab) {
  if (!tab || tab.readonly) return;
  try {
    tab.checked = await postJSON('/api/checked', { p: tab.id, path, on: yes });
  } catch (e) {
    toast(e.message || t('확인을 적지 못했습니다'));
    return;
  }
  emit('checked', tab);
  toast(yes ? t('확인함 — {path}', { path }) : t('확인 표시를 걷었습니다 — {path}', { path }));
}

/**
 * 경로들 가운데 확인한 것 — 리서치 지도 막대 (D236). {ok, changed, total}
 * @param {string[]} paths md 문서의 경로
 */
export function followOf(paths, tab = S.tab) {
  let ok = 0;
  let changed = 0;
  for (const p of paths) {
    const c = checkOf(p, tab);
    if (c?.state === 'ok') ok += 1;
    else if (c?.state === 'changed') changed += 1;
  }
  return { ok, changed, total: paths.length };
}

/** 확인의 글 — 메뉴의 힌트 등 */
export const checkText = (c) => (!c ? t('확인 전') : c.state === 'ok' ? t('✓ 확인함') : c.state === 'changed' ? t('확인 뒤 바뀜') : t('확인 전'));

// ---- 상태줄 ------------------------------------------------------------------------

/** 칸이 보는 md 문서의 경로 — 고칠 수 없는 프로젝트(예제 등)·코드 화면이면 '' */
function docPath(pane = S.pane) {
  const v = pane?.view;
  if (!v || !S.tab || S.tab.readonly || !v.classList.contains('md-body') || v.classList.contains('code-view')) return '';
  const path = v.dataset.docPath || '';
  return isMd(path) ? path : '';
}

function renderStatus() {
  const btn = $('#lec-st-checked');
  if (!btn) return;
  const path = docPath();
  btn.hidden = !path || !checkedOf();
  if (btn.hidden) return;
  const c = checkOf(path);
  btn.dataset.state = c?.state === 'ok' ? 'ok' : c?.state === 'changed' ? 'changed' : 'none';
  btn.querySelector('span').textContent = checkText(c);
  btn.title = c?.state === 'ok' ? t('{at} 에 확인했습니다 — 그 뒤로 바뀌지 않았습니다', { at: c.at })
    : c?.state === 'changed' ? t('{at} 에 확인한 뒤 바뀌었습니다 — 다시 읽고 확인함으로', { at: c.at })
      : t('읽고 납득했으면 확인함으로 — AI 가 쓴 것 가운데 내가 따라온 곳');
}

function statusMenu() {
  const path = docPath();
  if (!path) return;
  const c = checkOf(path);
  const open = asksOfPane().filter((a) => !a.solved).length;
  /** @type {MenuItem[]} */
  const items = [{ header: c?.state === 'ok' ? t('{at} 에 확인함', { at: c.at }) : c?.state === 'changed' ? t('{at} 에 확인한 뒤 바뀜', { at: c.at }) : t('확인 전') }];
  if (open) items.push({ header: t('풀이가 없는 물음 {n}곳이 남아 있습니다', { n: open }) });
  if (c?.state !== 'ok') {
    items.push({ label: c ? t('다시 확인함으로') : t('확인함으로'), tip: t('읽고 납득했으면 — .lectern/checked.md 에 지금 내용의 지문과 함께 적습니다. 문서가 바뀌면 다시 알립니다'), action: () => setChecked(path, true) });
  }
  if (c) items.push({ label: t('확인 표시 걷기'), tip: t('.lectern/checked.md 에서 이 문서의 줄만 — 문서는 그대로'), action: () => setChecked(path, false) });
  const r = $('#lec-st-checked').getBoundingClientRect();
  showMenu(r.left, r.top - 4 - 32 * items.length, items);
}

export function initChecked() {
  on('tab', () => { if (S.tab && !S.tab.checked) schedule(S.tab, 0); renderStatus(); });
  on('tree', () => schedule(S.tab));
  on('changed', () => schedule(S.tab, 500));   // 문서가 바뀌면 지문을 다시 — 적힌 문서만 서버가 읽는다
  on('checked', (tab) => { if (tab === S.tab) renderStatus(); });
  on('rendered', (pane) => { if (pane === S.pane) renderStatus(); });
  on('explain', renderStatus);
  on('view', renderStatus);
  on('pane', renderStatus);
  $('#lec-st-checked')?.addEventListener('click', statusMenu);
}
