// 하는 일 (S9): 오래 걸리는 계산의 진행과 멈춤. 폼·보기·명령 줄 어디서 시작했든 출력 기록 위의 한 줄에 — 무엇을 · 얼마나 왔는지 · 그만두기.
// 창이나 파일을 옮겨도 그 줄은 남는다. 짧은 일은 나오지 않는다 (engine.js 의 startWork 가 처음 묻는 때부터).

import { html, setHtml } from '/static/js/html.js';
import { S } from '/static/js/store.js';
import { t } from '/static/js/i18n.js';
import { stateOf, startWork, runningWork, engineInfo } from './engine.js';
import { part } from './frame.js';

/** @typedef {{key: any, label: string, el: HTMLElement | null, view: any, stop: () => void, back?: () => void}} Doing */

const backs = new WeakMap();   // 줄 → 초점이 돌아갈 곳

const jobsOf = (tab) => /** @type {Doing[]} */ (stateOf(tab).jobs ??= []);

/**
 * 일 하나를 맡긴다 — fn 은 표(work)를 받아 call 에 넘긴다. key 는 멈출 때 고르는 것(창, 또는 명령 줄의 파일), label 은 사람이 시킨 말,
 * back 은 이 줄에서 그만두었을 때 초점이 돌아갈 곳 (없으면 지금 창)
 * @template T
 * @param {any} tab
 * @param {{key: any, label: string, back?: () => void}} what
 * @param {(work: string) => Promise<T>} fn
 * @returns {Promise<T>}
 */
export async function doing(tab, { key, label, back }, fn) {
  const job = /** @type {Doing} */ ({ key, label, back, el: null, view: null, stop: () => {} });
  const work = startWork(tab, (view) => { job.view = view; if (tab === S.tab) drawWork(); });
  job.stop = work.stop;
  jobsOf(tab).push(job);
  try {
    return await fn(work.id);
  } finally {
    work.end();
    stateOf(tab).jobs = jobsOf(tab).filter((x) => x !== job);
    if (tab === S.tab) drawWork();
  }
}

/** 화면을 다시 불러오기 전에 시킨 일이 아직 돌면 그 줄을 잇는다 — 멈출 길이 없어지지 않게 */
async function adopt(tab) {
  const id = await runningWork(tab);
  if (!id || jobsOf(tab).length) return;
  const drop = () => { stateOf(tab).jobs = jobsOf(tab).filter((x) => x !== job); if (tab === S.tab) drawWork(); };
  const job = /** @type {Doing} */ ({ key: 'before', label: t('앞서 시킨 계산'), el: null, view: null, stop: () => {} });
  job.stop = startWork(tab, (view) => { job.view = view; if (tab === S.tab) drawWork(); }, { id, gone: drop }).stop;
  jobsOf(tab).push(job);
}

/** 오래 걸리는 계산이 도는 중인지 — 그 줄이 보일 만큼 */
export const longNow = (tab) => jobsOf(tab).some((x) => x.view);

/** 그 창·그 명령 줄에서 시킨 일을 멈춘다 */
export const stopDoing = (tab, key) => jobsOf(tab).filter((x) => x.key === key).forEach((x) => x.stop());

function rowOf(job) {
  if (job.el) return job.el;
  const el = document.createElement('div');
  el.className = 'st-work-row';
  setHtml(el, html`<code class="st-work-label" title="${job.label}">${job.label}</code><span class="st-work-text"></span><progress aria-label="${t('진행')}" hidden></progress>
    <span class="st-work-count"></span><button type="button" class="parts-send" title="${t('하던 계산을 그만둡니다 — 파일은 그대로입니다')}">${t('그만두기')}</button>`);
  /** @type {HTMLElement} */ (el.querySelector('button')).addEventListener('click', () => job.stop());
  job.el = el;
  if (job.back) backs.set(el, job.back);
  return el;
}

/** 지금 프로젝트의 하는 일들 — 줄은 한 번만 만들고 글만 고친다 (누르려는 단추가 바뀌지 않게) */
export function drawWork() {
  const box = /** @type {HTMLElement | null} */ (part('.st-work'));
  if (!box) return;
  if (S.tab && engineInfo().ready && !stateOf(S.tab).adopted) { stateOf(S.tab).adopted = true; adopt(S.tab); }
  const rows = S.tab ? jobsOf(S.tab).filter((x) => x.view) : [];
  for (const job of rows) {
    const el = rowOf(job);
    const { view } = job;
    const text = view.stopping ? t('그만두는 중…') : view.waiting ? t('앞의 계산이 끝나기를 기다리는 중…') : view.head || t('계산하는 중…');
    /** @type {HTMLElement} */ (el.querySelector('.st-work-text')).textContent = text;
    const bar = /** @type {HTMLProgressElement} */ (el.querySelector('progress'));
    bar.hidden = view.share === null;
    if (view.share !== null) bar.value = view.share;
    /** @type {HTMLElement} */ (el.querySelector('.st-work-count')).textContent = [view.count, view.time ? t('{n}초', { n: view.time }) : ''].filter(Boolean).join(' · ');
    /** @type {HTMLButtonElement} */ (el.querySelector('button')).setAttribute('aria-disabled', String(view.stopping));   // disabled 로 두면 초점을 잃는다
  }
  const els = rows.map(rowOf);
  const held = [...box.children].find((x) => x.contains(document.activeElement));
  if (els.length !== box.children.length || els.some((x, i) => box.children[i] !== x)) box.replaceChildren(...els);
  box.hidden = !els.length;
  if (held && !box.contains(document.activeElement)) (backs.get(held) || (() => stateOf(S.tab).active?.el?.focus()))();
}
