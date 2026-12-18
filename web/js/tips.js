// 시작할 때 팁 (D245): Lectern 을 켤 때 팁 하나를 문서 칸 오른쪽 아래의 작은 카드로 보인다 — 켤 때마다 다음 팁 (차례는 설정
// tip_next — Lectern 이 기록). 팁은 web/help/tips.json (한국어·영어를 한 항목에, 설명서 쪽과 따라 해 보기 과정을 가리킨다).
// - 끄기는 카드의 '시작할 때 팁 보이기' 나 설정 › 일반 (startup_tips). 껐어도 명령 찾기의 '팁 보기' 로 언제든.
// - 보이지 않는 때: 독립창, 따라 해 보기의 과제 카드가 떠 있을 때 (할 일이 이미 있다), 발표 중.
// - 파일을 만들거나 고치지 않는다 — 설정의 두 값만. 팁은 앱에 든 파일만 읽는다 (밖에 요청하지 않는다).

import { S, on, emit } from './store.js';
import { getJSON, saveConfig, remoteMode } from './api.js';
import { $, toast } from './util.js';
import { html, setHtml } from './html.js';
import { t, LANG } from './i18n.js';
import { solo } from './solo.js';

/** @typedef {{id: string, ko: string, en: string, keys?: string, manual?: string, course?: string, pc?: boolean}} Tip */

/** @type {Promise<Tip[]> | null} */
let loading = null;
let shown = -1;   // 카드에 보이는 팁의 차례 (-1 이면 닫힘)

const card = () => $('#lec-tip');

/** 팁 목록 — 원격 모드에서는 이 PC 에서만 되는 것(pc)을 뺀다 */
export function loadTips() {
  loading ??= getJSON('/static/help/tips.json')
    .then((list) => (Array.isArray(list) ? list : []).filter((x) => x && x.id && !(x.pc && remoteMode())))
    .catch(() => {
      loading = null;   // 다음에 다시
      return [];
    });
  return loading;
}

const textOf = (tip) => (LANG === 'en' ? tip.en : tip.ko) || tip.ko || '';

/** 앱을 켤 때 한 번 (main.js) — 설정이 켜져 있고 할 일이 없을 때만 */
export async function startupTip() {
  if (solo || S.config?.startup_tips === false) return;
  const list = await loadTips();
  if (!list.length || busy()) return;
  const next = Number.isInteger(S.config?.tip_next) ? S.config.tip_next : 0;
  showTip(((next % list.length) + list.length) % list.length, list);
}

/** 이미 할 일이 화면에 있다 — 과제 카드·발표 */
function busy() {
  const tutor = $('#lec-tutor-card');
  return (tutor && !tutor.hidden) || !!$('#lec-present:not([hidden])');
}

/**
 * 팁 하나를 카드로. i 가 없으면 다음 차례 (명령 찾기의 '팁 보기'). 보인 팁의 다음을 tip_next 로 적는다 — 다음에 켤 때 그것부터
 * @param {number} [i]
 * @param {Tip[]} [list]
 */
export async function showTip(i, list) {
  list ??= await loadTips();
  if (!list.length) {
    toast(t('팁을 읽지 못했습니다 — F5 를 누르면 다시 불러옵니다'), 'error');
    return;
  }
  if (i == null) {
    const next = Number.isInteger(S.config?.tip_next) ? S.config.tip_next : 0;
    i = shown >= 0 ? shown + 1 : next;
  }
  shown = ((i % list.length) + list.length) % list.length;
  saveConfig({ tip_next: (shown + 1) % list.length });
  draw(list);
}

function draw(list) {
  const el = card();
  if (!el) return;
  const tip = list[shown];
  const keys = (tip.keys || '').split(' / ').filter(Boolean);
  setHtml(el, html`<div class="lec-tip-top">
      <svg class="lec-tip-icon" aria-hidden="true"><use href="#i-bulb"/></svg><b>${t('팁')}</b><span class="lec-tip-n">${t('{a}/{b}', { a: shown + 1, b: list.length })}</span><span class="tb-spacer"></span>
      <button type="button" class="icon-btn small" data-act="close" title="${t('닫기 (Esc)')}" aria-label="${t('닫기')}"><svg><use href="#i-close"/></svg></button></div>
    <p class="lec-tip-text">${textOf(tip)}</p>
    ${keys.length ? html`<p class="lec-tip-keys">${keys.map((k, n) => html`${n ? ' / ' : ''}<kbd>${k}</kbd>`)}</p>` : ''}
    <div class="lec-tip-acts">
      ${tip.manual ? html`<button type="button" class="text-btn" data-act="manual" title="${t('사용설명서의 그 쪽을 엽니다')}">${t('설명서에서 보기')}</button>` : ''}
      ${tip.course ? html`<button type="button" class="text-btn" data-act="course" title="${t('연습 폴더에서 이 기능을 하나씩 따라 합니다')}">${t('따라 해 보기')}</button>` : ''}
      <span class="tb-spacer"></span>
      <button type="button" data-act="next">${t('다음 팁')}</button></div>
    <label class="lec-tip-start"><input type="checkbox" data-act="start"${S.config?.startup_tips === false ? '' : html` checked`}> ${t('시작할 때 팁 보이기')}</label>`);
  el.hidden = false;
  el.dataset.tip = tip.id;
  requestAnimationFrame(place);
}

export function closeTip() {
  const el = card();
  if (el) el.hidden = true;
  shown = -1;
}

/** 문서 칸의 오른쪽 아래 — 따라 해 보기의 과제 카드와 같은 자리 (둘이 함께 뜨지 않는다) */
function place() {
  const el = card();
  const r = $('#lec-panes')?.getBoundingClientRect();
  if (!el || el.hidden || !r || !r.width) return;
  el.style.right = `${Math.max(8, Math.round(window.innerWidth - r.right + 14))}px`;
  el.style.bottom = `${Math.max(8, Math.round(window.innerHeight - r.bottom + 14))}px`;
}

async function onClick(e) {
  const btn = /** @type {HTMLElement | null} */ (e.target instanceof Element ? e.target.closest('[data-act]') : null);
  if (!btn || btn.matches('input')) return;
  const list = await loadTips();
  const tip = list[shown];
  switch (btn.dataset.act) {
    case 'close': closeTip(); break;
    case 'next': showTip(shown + 1, list); break;
    case 'manual':
      if (tip?.manual) emit('manual-page', tip.manual);   // help.js — 쪽 번호로 (D241)
      break;
    case 'course':
      if (!tip?.course) break;
      closeTip();
      emit('tutor', tip.course);   // tutor.js — 그 과정을 연다 (연습 폴더가 없으면 만들 자리부터)
      break;
  }
}

function onChange(e) {
  const box = e.target;
  if (!(box instanceof HTMLInputElement) || box.dataset.act !== 'start') return;
  saveConfig({ startup_tips: box.checked });
  if (!box.checked) toast(t("다음부터 시작할 때 팁을 보이지 않습니다 — 설정 › 일반에서 다시 켭니다. 명령 찾기의 '팁 보기' 로 언제든 봅니다"), '', 7000);
}

export function initTips() {
  const el = card();
  if (!el || solo) return;
  el.addEventListener('click', onClick);
  el.addEventListener('change', onChange);
  el.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      e.stopPropagation();
      closeTip();
    }
  });
  on('tutor', closeTip);   // 과정을 열면 과제 카드가 그 자리에 — 팁은 걷는다
  const tutor = $('#lec-tutor-card');   // 과정 창에서 고르거나 이어 해도 — 과제 카드가 뜨면 팁은 걷는다 (같은 자리)
  if (tutor) new MutationObserver(() => { if (!tutor.hidden) closeTip(); }).observe(tutor, { attributes: true, attributeFilter: ['hidden'] });
  on('term-panel', () => requestAnimationFrame(place));
  new ResizeObserver(() => requestAnimationFrame(place)).observe($('#lec-panes'));
}
