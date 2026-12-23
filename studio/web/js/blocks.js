// equion 이 보낸 화면 자료를 그린다 — 블록(md·list·buttons)과 결과 md. 화면 낱말은 data.js 의 V2_UI (옛 D252).
// 결과의 표·차트·그림은 보고서 본문과 같은 렌더러로 그리되 모양은 분석 공간의 것이다 (S15) — 결과 자리에는 본문의 class(md-body)를 남기지 않아 문서 스타일이 닿지 않는다.
// 문서 스타일에서 따르는 것은 밝은지 어두운지뿐이고, 보고서로 보낸 뒤에는 그 보고서의 스타일을 따른다.

import { html, raw, setHtml } from '/static/js/html.js';
import { S } from '/static/js/store.js';
import { renderMarkdown } from '/static/js/markdown.js';
import { sanitizeHtml, prepareParts, resolveRef, finishPart, settlePart } from '/static/js/doc.js';
import { renderCharts } from '/static/js/charts.js';
import { renderMermaid } from '/static/js/mermaid.js';
import { arrange } from './panels.js';
import { exhibitsIn } from './sourcedata.js';

/** 객체의 종류 → 아이콘 (equion 의 아이콘 낱말) */
const ICON = { equation: 'i-text', model: 'i-gather', note: 'i-note', chart: 'i-chart', table: 'i-table', other: 'i-text', series: 'i-series', group: 'i-group', scenario: 'i-scenario' };
export const iconOf = (word) => ICON[word] || 'i-text';
/** 아이콘 → 종류의 색 (studio.css 의 --k-…) — 목록 · 창의 탭 · 창의 머리가 같은 색을 쓴다 (S15) */
const INK = { 'i-text': 'k-eq', 'i-gather': 'k-model', 'i-scenario': 'k-model', 'i-chart': 'k-graph', 'i-table': 'k-graph', 'i-series': 'k-series', 'i-group': 'k-series' };
export const inkOf = (icon) => INK[icon] || 'k-file';

export const doAttr = (cmd) => JSON.stringify(cmd || {});
/** 폼이 열리는 것은 이름 뒤에 … */
export const verbLabel = (x) => ((x.form === true || x.do?.form) && !/…$/.test(x.label) ? `${x.label}…` : x.label);
export const smallMd = (md) => raw(sanitizeHtml(renderMarkdown(String(md || '')).html));

/**
 * 블록 하나 — md · list · buttons (form 은 폼 자리에). object: 객체 창 — 결과 자리를 바꾸는 단추(into)는 눌린 모양과 숫자 키를 갖는다.
 * from: 이 줄의 첫 보기 단추의 순번 (숫자 키 — 1 부터 9 까지)
 */
export function blockHtml(b, object = false, from = 0) {
  if (b.type === 'md') return html`<div class="eq-block eq-md">${smallMd(b.md)}</div>`;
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
  const views = viewCount(b) > 0;   // 보기가 있는 줄은 탭으로, 할 일뿐인 줄은 한 줄로 — 넘치는 것은 '더 보기' 뒤에 (panels.js 의 fitRow)
  return html`<section class="eq-verbs ${views ? 'views' : 'tasks'}" title="${b.note || ''}">${title}<div class="eq-button-row">${items.map((x) => {
    if (x.into !== 'view') return html`<button type="button" class="${views ? 'eq-tab off' : 'eq-task'}" data-do="${doAttr(x.do)}" title="${x.tip || ''}">${verbLabel(x)}</button>`;
    n += 1;
    return html`<button type="button" class="eq-tab" data-into="view" data-vid="${x.id || ''}" data-do="${doAttr(x.do)}" aria-pressed="false" title="${x.tip || ''}">${n <= 9 ? html`<kbd>${n}</kbd>` : ''}${x.label}</button>`;
  })}<button type="button" class="eq-over-btn" data-act="more" aria-haspopup="menu" hidden></button></div></section>`;
}

export const viewCount = (b) => (b.type === 'buttons' ? (b.items || []).filter((x) => x.into === 'view').length : 0);

/** 차트의 색 — 문서 스타일이 아니라 분석 공간의 색으로 (S15) */
function inks() {
  const css = getComputedStyle(document.getElementById('lec-space') || document.documentElement);
  const v = (name) => css.getPropertyValue(name).trim();
  return { dark: document.documentElement.dataset.ui === 'dark', text: v('--a-fg'), line: v('--a-mute'), border: v('--a-line'), bg: v('--a-sheet') };
}

/**
 * 결과 md 를 본문과 같은 규칙으로 box 에. panels: 절마다 제 틀에 (S15 — 창의 결과. 폼의 미리보기는 그대로 한 덩어리), facts: 앞글 대신 보일 짝들
 */
export async function drawMd(box, md, { tab, path, panels = false, facts = null }) {
  const { html: markup } = renderMarkdown(md, { math: S.config.math !== false });
  setHtml(box, raw(sanitizeHtml(markup)));
  box.classList.add('md-body');   // 캡션과 표를 한 상자로 묶는 코어의 규칙이 이 이름을 본다 — 묶고 나면 뗀다 (그사이 화면에 그려지지 않는다)
  prepareParts(box);
  finishPart(box, path, tab);
  if (panels) arrange(box, { count: exhibitsIn(md.replace(/\r\n?/g, '\n').split('\n')).length, facts });
  box.classList.remove('md-body');
  if (box.querySelector('pre.mermaid, pre.lec-chart')) {
    await renderMermaid(box);
    await renderCharts(box, { tab, path, sanitize: sanitizeHtml, resolveRef, colors: inks });
    settlePart(box);
  }
}
