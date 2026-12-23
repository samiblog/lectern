// 별표 (D260): 왼쪽 목록의 문서·자료·코드·폴더를 우클릭해 별표를 단다 — 프로젝트의 .lectern/stars.md 에 (서버 lectern/stars.py).
// 이름 옆의 ★ 은 사이드바의 목록들(파일 탭의 묶음·최근 변경·검색의 이름)이 starHtml 로 그리고, 별표한 것만 모은 '별표' 묶음은 others.js 가 그린다.
//
// - 쓰는 것은 사람이 메뉴에서 고를 때만 (원칙 1 의 예외 — POST /api/stars). 문서 자체는 고치지 않는다. 보기만 하는 프로젝트(예제)에는 항목이 없다.
// - 이름을 바꾸면 서버가 새 이름으로 옮긴다 (D66 의 길에서만). 다른 곳에서 옮기거나 지운 것은 'missing' 으로 남아 사람이 뗀다.
// - 다시 읽는 때: 프로젝트를 열 때, 파일이 생기거나 지워질 때, 창으로 돌아올 때, F5 — AI 가 stars.md 를 고쳤을 수 있다 (숨긴 폴더라 감시가 알리지 않는다).

import { S, on, emit } from './store.js';
import { getJSON, postJSON } from './api.js';
import { html } from './html.js';
import { toast, basename } from './util.js';
import { t } from './i18n.js';

export const STARS_FILE = '.lectern/stars.md';
const timers = new WeakMap();

/** 받은 것을 탭에 — 경로로 바로 찾게 set 을 함께 */
function take(tab, items) {
  const before = tab.stars && JSON.stringify(tab.stars.items);
  tab.stars = { items, set: new Set(items.map((x) => x.path)) };
  if (JSON.stringify(items) !== before) emit('stars', tab);   // 그대로면 목록을 다시 그리지 않는다
}

/** 별표한 것 — [{path, type: dir | file, state: ok | missing}], 단 차례 */
export const starsOf = (tab = S.tab) => tab?.stars?.items ?? [];
export const isStar = (path, tab = S.tab) => !!tab?.stars?.set.has(path);

/** 이름 옆의 별 — .label 바로 뒤에. 별이 있으면 .label 에 starCls 도 (이름 폭만 차지하게) */
export const starHtml = (path) => (isStar(path) ? html`<span class="star-mark" role="img" aria-label="${t('별표')}">★</span>` : '');
export const starCls = (path) => (isStar(path) ? ' starred' : '');

/**
 * 우클릭의 별표 항목 — 모두 별표가 있으면 떼기, 아니면 달기. 보기만 하는 프로젝트면 []
 * @param {string[]} paths
 * @returns {MenuItem[]}
 */
export function starItems(paths) {
  const list = paths.filter(Boolean);
  if (!S.tab || S.tab.readonly || !list.length) return [];
  const off = list.every((p) => isStar(p));
  const n = list.length;
  const label = off ? (n > 1 ? t('☆ 별표 떼기 ({n}개)', { n }) : t('☆ 별표 떼기')) : n > 1 ? t('★ 별표 달기 ({n}개)', { n }) : t('★ 별표 달기');
  return [{ label, tip: off ? t('파일은 그대로 두고 별표만 뗍니다') : t("이름 옆에 ★ — 왼쪽 맨 위 '별표' 묶음에 모입니다"), action: () => setStars(list, !off) }];
}

/** 별표를 달거나(yes) 뗀다 — 사람이 고를 때만 */
export async function setStars(paths, yes, tab = S.tab) {
  if (!tab || tab.readonly) return;
  const first = !starsOf(tab).length;
  try {
    take(tab, (await postJSON('/api/stars', { p: tab.id, paths, on: yes })).items);
  } catch (e) {
    toast(e.message || t('별표를 적지 못했습니다'), 'error');
    return;
  }
  const what = paths.length > 1 ? t('{n}개', { n: paths.length }) : basename(paths[0]);
  toast(!yes ? t('별표를 뗐습니다: {what}', { what }) : first ? t("별표를 달았습니다: {what} — 왼쪽 맨 위 '별표' 묶음에 모입니다", { what }) : t('별표를 달았습니다: {what}', { what }));
}

async function load(tab) {
  if (!tab?.id) return;
  try {
    take(tab, (await getJSON(`/api/stars?p=${encodeURIComponent(tab.id)}`)).items);
  } catch {
    if (!tab.stars) take(tab, []);   // 읽지 못하면 별표 없이 — 다음에 다시 읽는다
  }
}

/** 이름을 바꾼 파일의 별표를 바로 새 이름으로 (rename.js — 파일은 서버가 고친다, 여기서는 화면만) */
export function moveStar(tab, from, to) {
  if (isStar(from, tab)) take(tab, starsOf(tab).map((x) => (x.path === from ? { ...x, path: to } : x)));
}

/** 곧 다시 읽는다 (잇달아 불리면 한 번) */
export function refreshStars(tab = S.tab, ms = 300) {
  if (!tab) return;
  clearTimeout(timers.get(tab));
  timers.set(tab, setTimeout(() => load(tab), ms));
}

export function initStars() {
  on('tab', () => { if (S.tab && !S.tab.stars) refreshStars(S.tab, 0); });
  on('tree', () => refreshStars());
  on('others', (tab) => { if (tab === S.tab) refreshStars(tab); });
  window.addEventListener('focus', () => refreshStars());
}
