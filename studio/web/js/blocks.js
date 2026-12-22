// equion 이 보낸 화면 자료를 그린다 — 블록(md·list·buttons)과 결과 md. 화면 낱말은 data.js 의 V2_UI (옛 D252).
// 결과의 표·차트·그림은 보고서 본문과 같은 렌더러로 — 사람이 고른 문서 스타일과 색 조합 그대로다.

import { html, raw, setHtml } from '/static/js/html.js';
import { S } from '/static/js/store.js';
import { renderMarkdown } from '/static/js/markdown.js';
import { sanitizeHtml, prepareParts, resolveRef, finishPart, settlePart } from '/static/js/doc.js';
import { renderCharts } from '/static/js/charts.js';
import { renderMermaid } from '/static/js/mermaid.js';
import { fitTables } from '/static/js/tablefit.js';

/** 객체의 종류 → 아이콘 (equion 의 아이콘 낱말) */
const ICON = { equation: 'i-text', model: 'i-gather', note: 'i-note', chart: 'i-chart', table: 'i-table', other: 'i-text', series: 'i-series', group: 'i-group', scenario: 'i-scenario' };
export const iconOf = (word) => ICON[word] || 'i-text';

export const doAttr = (cmd) => JSON.stringify(cmd || {});
/** 폼이 열리는 것은 이름 뒤에 … */
export const verbLabel = (x) => ((x.form === true || x.do?.form) && !/…$/.test(x.label) ? `${x.label}…` : x.label);
export const smallMd = (md) => raw(sanitizeHtml(renderMarkdown(String(md || '')).html));

/**
 * 블록 하나 — md · list · buttons (form 은 폼 자리에). object: 객체 창 — 결과 자리를 바꾸는 단추(into)는 눌린 모양과 숫자 키를 갖는다.
 * from: 이 줄의 첫 보기 단추의 순번 (숫자 키 — 1 부터 9 까지)
 */
export function blockHtml(b, object = false, from = 0) {
  if (b.type === 'md') return html`<div class="eq-block md-body">${smallMd(b.md)}</div>`;
  const title = b.title ? html`<div class="eq-block-title">${b.title}</div>` : '';
  const items = b.items || [];
  if (b.type === 'list') {
    return html`<section class="eq-block eq-list">${title}${items.length
      ? items.map((x) => html`<button type="button" class="eq-list-item" data-do="${doAttr(x.do)}" title="${x.tip || x.desc || ''}"><span class="eq-list-label">${x.label}</span>${x.desc ? html`<small>${x.desc}</small>` : ''}</button>`)
      : html`<p class="eq-empty">${b.empty || ''}</p>`}</section>`;
  }
  if (b.type !== 'buttons') return '';
  if (!object) {
    return html`<section class="eq-block eq-buttons">${title}<div class="eq-button-row">${items.map((x) => html`<button type="button" class="${x.primary ? 'primary' : 'parts-send'}" data-do="${doAttr(x.do)}" title="${x.tip || ''}">${x.label}</button>`)}</div>${b.note ? html`<p class="eq-note">${b.note}</p>` : ''}</section>`;
  }
  let n = from;
  return html`<section class="eq-block eq-buttons eq-verbs" title="${b.note || ''}">${title}<div class="eq-button-row">${items.map((x) => {
    if (x.into !== 'view') return html`<button type="button" class="parts-send" data-do="${doAttr(x.do)}" title="${x.tip || ''}">${verbLabel(x)}</button>`;
    n += 1;
    return html`<button type="button" class="parts-send" data-into="view" data-vid="${x.id || ''}" data-do="${doAttr(x.do)}" aria-pressed="false" title="${x.tip || ''}">${n <= 9 ? html`<kbd>${n}</kbd>` : ''}${x.label}</button>`;
  })}</div></section>`;
}

export const viewCount = (b) => (b.type === 'buttons' ? (b.items || []).filter((x) => x.into === 'view').length : 0);

/** 결과 md 를 본문과 같은 규칙으로 box 에 */
export async function drawMd(box, md, { tab, path }) {
  const { html: markup } = renderMarkdown(md, { math: S.config.math !== false });
  setHtml(box, raw(sanitizeHtml(markup)));
  prepareParts(box);
  finishPart(box, path, tab);
  fitTables(box);
  if (box.querySelector('pre.mermaid, pre.lec-chart')) {
    await renderMermaid(box);
    await renderCharts(box, { tab, path, sanitize: sanitizeHtml, resolveRef });
    settlePart(box);
  }
}
