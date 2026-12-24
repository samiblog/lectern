// 문서의 마인드맵 보기 (D262): 문서 하나를 글·나란히·마인드맵 세 모양으로 본다 — 문서 탭 줄의 오른쪽 [글 · 나란히 · 마인드맵], Alt+G.
// 파일은 하나다. 나무는 원문의 줄에서 바로 짓고(doctree.js), 문서가 바뀌면(한 줄 편집·AI 가 고침) 마인드맵도 그 자리에서 다시 그린다. 가지를 고치고 옮기는 것은 mapedit.js (D264).
// 그리기는 리서치 지도(mindmap.js, D225)와 같은 Markmap — 처음 켤 때 불러온다. 색·굵기·바탕은 고른 마인드맵 스타일(mapstyles.js, D263).
//
// - 나란히: 글은 왼쪽, 마인드맵은 오른쪽 (좁은 칸은 위아래). 가지를 누르면 글이 그 줄로, 글의 현재 줄이 바뀌면 그 가지가 표시된다. 경계를 끌어 폭을 바꾼다.
// - 마인드맵: 문서 칸을 덮는다. 글은 그대로 아래에 있고(스크롤·현재 줄을 잃지 않는다) 누르거나 초점을 받지 못한다(inert). 표·차트·줄인 문단을 누르면 아래에 실제 모습의 카드.
//   글에서 하는 일(찾기·한 줄 편집·넣기)을 시키면 나란히로 바꾼다 ('need-text').
// - 처음에는 글이 읽히는 크기(MIN_SCALE)로 다 들어가는 데까지만 펼친다 — 모두, 아니면 얕은 수준까지. 접고 펼친 것은 문서마다 이번 실행 동안 기억한다.
// - 휠은 확대 (D265), 빈 곳을 끌거나 Shift+휠은 옮기기. 키는 마인드맵에 초점이 있을 때만: 화살표로 가지를 옮기고 Space 로 접고 펴고 Enter 로 그 자리에서 고친다. 문서의 현재 줄 키는 듣지 않는다 (spotlight.js 의 NOT_KEYS).
// - 어느 모양으로 보는지는 문서 탭마다·문서마다 이번 실행 동안만. 새로 연 문서는 늘 글이다. 설정에는 Alt+G 가 켤 모양(docmap)과 나란히의 폭(docmap_width)만.
// - 슬라이드(장 모아 보기가 있다)·리서치 지도(자기 마인드맵이 있다)·html·PDF·코드에는 없다. 모두 펼치기 중에는 글만. 인쇄에는 나오지 않는다.

import { S, on, emit } from './store.js';
import { saveConfig } from './api.js';
import { html, raw, setHtml } from './html.js';
import { t } from './i18n.js';
import { $, isMd, basename, lineRef, copyText, toast } from './util.js';
import { markmap } from './mindmap.js';
import { docTree, flatten, nodeAtLine, runsOf, visibleText, keysOf, EXHIBITS } from './doctree.js';
import { PARTS, partNodes } from './toc.js';
import { blockOfLine } from './lineunits.js';
import { unfoldTo } from './fold.js';
import { followLine, hereLine, editHere, overlayOpen, revealAt } from './spotlight.js';
import { showMenu } from './ui.js';
import { sendItem } from './aitool.js';
import { renderTex } from './markdown.js';
import { LINE, mapStyle, mapStyles, mapLook, schemeOf, nodeCss, thumb } from './mapstyles.js';
import { bindMapEdit, closeEditor, grabbable, mapEditItems, mapEditKey, placeEditor } from './mapedit.js';
import { bindWheelZoom, STEP_MS, STEPS, stepFrom, zoomAt } from './mapzoom.js';

const FIT = 0.94;           // 맞출 때 가장자리에 남기는 몫
const MOST = 300;           // 한꺼번에 보일 수 있는 끝 가지의 수 (큰 화면에서도 150줄 남짓이다)
const MIN_SCALE = 0.78;     // 저절로 맞출 때 글을 줄이는 끝 — 14px 글이 11px 남짓
const MAX_SCALE = 1.15;     // 작은 나무를 키우는 끝
const PAD = 22;             // 보이게 옮길 때 가장자리에서 띄울 폭 (px)
const RATIO = 0.5;          // 나란히의 마인드맵 폭 — 칸의 몫
const NARROW = 720;         // 칸이 이보다 좁으면 나란히를 위아래로 (px)
const MODES = ['text', 'split', 'map'];
const LONG = { item: 160, para: 130, head: 120, root: 90 };   // 가지에 적는 글의 길이 — 넘으면 줄이고 카드·글에서 전문을

const live = new Set();     // 그린 마인드맵 — 칸이 닫히면 걷는다 (Markmap 은 전역 훅에 자신을 단다)
let boxes = 0;

/** 칸의 상태: 문서 경로 → 모양 · 접고 펼친 것 */
const stateOf = (pane) => (pane.docmap ??= { modes: new Map(), folds: new Map(), box: null });

// ---- 볼 수 있는 문서 ------------------------------------------------------------------------------

function isResearch(lines) {
  if ((lines[0] || '').trim() !== '---') return false;
  for (let i = 1; i < Math.min(lines.length, 300); i += 1) {
    if (/^(---|\.\.\.)\s*$/.test(lines[i])) return false;
    if (/^lectern\s*:\s*["']?research["']?\s*$/i.test(lines[i])) return true;
  }
  return false;
}

/** 칸이 마인드맵으로 볼 수 있는 문서를 보이는지 — 그 경로, 아니면 '' */
function pathOf(pane) {
  const v = pane?.view;
  const src = pane?.source;
  if (!pane?.tab || !v || !src?.lines || !isMd(src.path || '') || v.dataset.docPath !== src.path) return '';
  if (!v.classList.contains('md-body') || v.classList.contains('code-view') || v.classList.contains('lec-marp') || isResearch(src.lines)) return '';
  return src.path;
}

const spreadOn = () => document.documentElement.classList.contains('spread-on');

/** 그 칸의 지금 모양 — 볼 수 없는 화면이면 null */
export function docMapMode(pane = S.pane) {
  const path = pathOf(pane);
  return path ? stateOf(pane).modes.get(path) || 'text' : null;
}

// ---- 가지의 글 ------------------------------------------------------------------------------------

const ICONS = { table: 'i-table', chart: 'i-chart', diagram: 'i-diagram', figure: 'i-image', code: 'i-code', math: 'i-math', textbox: 'i-textbox', box: 'i-box', quote: 'i-box', notes: 'i-note' };
const nameOf = (kind) => (kind === 'quote' ? t('인용') : kind === 'notes' ? t('각주') : PARTS[kind]?.name ?? '');
const icon = (kind) => html`<svg class="dm-icon"><use href="#${ICONS[kind]}"/></svg>`;

/** 글의 조각들 → HTML (값은 html`` 이 이스케이프한다, 수식은 KaTeX 가 그린 것) */
const runsHtml = (runs, refs = {}) => runs.map((r) => {
  if (r.note != null) return refs[r.note] ? html`<sup class="dm-ref" title="${t('각주 {n}', { n: refs[r.note] })}">${refs[r.note]}</sup>` : '';
  if (r.tex != null) return S.config.math === false ? `$${r.tex}$` : raw(renderTex(r.tex, false));
  let out = /** @type {any} */ (r.s);
  if (r.code) out = html`<code>${out}</code>`;
  if (r.bold) out = html`<b>${out}</b>`;
  if (r.italic) out = html`<i>${out}</i>`;
  if (r.strike) out = html`<s>${out}</s>`;
  if (r.mark) out = html`<mark class="${r.mark}">${out}</mark>`;
  return out;
});

const count = (node) => node.children.reduce((n, c) => n + 1 + count(c), 0);

/** 가지 하나의 {html, more(글을 줄였는지), full(전문)} */
function labelOf(node, refs) {
  const { kind } = node;
  if (kind === 'notes') return { body: [icon(kind), t('각주 {n}개', { n: node.count })], more: true, full: '' };
  if (EXHIBITS.has(kind)) {   // 표·차트·그림·코드·수식 — 캡션, 없으면 안의 것
    const name = nameOf(kind);
    if (kind === 'math' && !node.caption) {
      const short = node.text.length <= 160 && !/\\begin|\n\s*\n/.test(node.text);
      return { body: short && S.config.math !== false ? [raw(renderTex(node.text, false))] : [icon(kind), name], more: true, full: '' };
    }
    const text = kind === 'code' && !node.caption ? node.text || node.lang : visibleText(node.caption || node.text || node.name || node.lang || '');
    const own = !!node.caption;
    const shown = text.length > 90 ? `${text.slice(0, 89)}…` : text;
    return { body: [icon(kind), own || !shown ? html`<span>${shown || name}</span>` : html`<span class="dm-soft">${shown}</span>`], more: true, full: `${name}${text ? ` — ${text}` : ''}` };
  }
  const title = kind === 'textbox' || kind === 'root' || kind === 'head';
  const r = runsOf(node.text || (kind === 'textbox' ? nameOf(kind) : ''), { max: LONG[kind] ?? LONG.para, sentence: kind === 'para' || kind === 'box' || kind === 'quote' });
  const mark = node.num || (node.mark && !/[□■ㅁ▢▣○●ㅇ◎◦\-–—－·ㆍ•∙‧]/.test(node.mark) ? node.mark : '');   // 차례를 뜻하는 머리 글자만 (□·○ 는 가지의 수준이 말한다)
  const body = [
    ICONS[kind] ? icon(kind) : '', node.task ? html`<span class="dm-task">${node.task === 'x' ? '☑' : '☐'}</span> ` : '', mark ? html`<span class="dm-num">${mark}</span> ` : '',
    node.lead ? html`<b>${runsHtml(runsOf(node.lead, { max: 80 }).runs, refs)}</b>${node.text ? ' — ' : ''}` : '', title ? html`<span>${runsHtml(r.runs, refs)}</span>` : runsHtml(r.runs, refs), r.more ? html`<span class="dm-soft">\u00a0…</span>` : '',
  ];
  return { body, more: r.more, full: r.more ? [node.lead, node.text].filter(Boolean).map(visibleText).join(' — ') : '' };
}

/** 가지 하나의 HTML — Markmap 이 노드 안에 넣는다 */
function content(box, node, depth, b) {
  const { body, more, full } = labelOf(node, box.tree.children.at(-1)?.refs);
  const n = count(node);
  const look = box.look.node(depth, b, node.kind === 'root' || node.kind === 'head');
  const css = nodeCss(look);
  const sub = node.kind === 'root' && node.sub ? html`<small class="dm-sub">${node.sub.length > 90 ? `${node.sub.slice(0, 89)}…` : node.sub}</small>` : '';   // 부제 (D266)
  return html`<span class="dm-n dm-${node.kind}${node.alert ? ` dm-a-${node.alert.toLowerCase()}` : ''}${depth === 1 ? ' dm-top' : ''}${look.bg || look.bd ? ' dm-chip' : ''}${look.bar ? ' dm-bar' : ''}${look.hl ? ' dm-hl' : ''}${EXHIBITS.has(node.kind) || node.kind === 'notes' ? ' dm-part' : ''}" data-i="${node.i}" id="${box.id}-${node.i}"${css ? html` style="${css}"` : ''} role="treeitem" aria-level="${depth + 1}"${
    more ? html` data-more` : ''}${full ? html` title="${full.length > 400 ? `${full.slice(0, 399)}…` : full}"` : ''}>${body}${sub}${n ? html`<i class="dm-count">${n}</i>` : ''}</span>`.text;
}

// ---- 접고 펼친 것 ---------------------------------------------------------------------------------

/** 지금 접고 펼친 것을 적어 둔다: 이름 → 접힘, 자리 → 이름 (제목을 고쳐 이름이 달라져도 같은 자리의 것으로 잇는다) */
function saveFolds(box) {
  if (box.settling) return;   // 재느라 펼쳐 둔 것은 사람이 본 모양이 아니다
  const fold = new Map();
  const at = new Map();
  for (const { d, pos } of walk(box)) {
    if (!d.children.length) continue;
    fold.set(box.keys[d.payload.i], !!d.payload.fold);
    at.set(pos, box.keys[d.payload.i]);
  }
  stateOf(box.pane).folds.set(box.dataset.path, { fold, at, level: box.level, auto: box.auto });
}

/** Markmap 이 들고 있는 가지들 [{d, pos, depth, parent}] — 문서 차례 (접힌 것도) */
function walk(box) {
  const out = [];
  const step = (d, pos, depth, parent) => {
    out.push({ d, pos, depth, parent });
    d.children.forEach((c, i) => step(c, `${pos}/${i}`, depth + 1, d));
  };
  if (box.mm?.state?.data) step(box.mm.state.data, '', 0, null);
  return out;
}

const dataOf = (box, i) => walk(box).find((x) => x.d.payload.i === i) ?? null;

/** 접은 것 아래에 있지 않은 가지들 */
function visible(box) {
  const out = [];
  const step = (d, depth, parent) => {
    out.push({ d, depth, parent });
    if (!d.payload.fold) d.children.forEach((c) => step(c, depth + 1, d));
  };
  if (box.mm?.state?.data) step(box.mm.state.data, 0, null);
  return out;
}

/** 보이는 가지들이 화면에서 차지하는 자리 — 칸(.lec-docmap) 안의 px [{i, x, y, w, h, k, sx, sy(svg 안의 자리)}] */
function places(box, only = null) {
  const { x, y, k } = viewOf(box);
  const { left, top } = frame(box);
  return visible(box).filter((v) => v.d.state?.rect && (only == null || v.d.payload.i === only)).map(({ d }) => {
    const at = d.state.rect;
    const [sx, sy] = [at.x * k + x, at.y * k + y];
    return { i: d.payload.i, x: sx + left, y: sy + top, w: at.width * k, h: at.height * k, k, sx, sy };
  });
}

/** 가지 하나의 자리. 접혀 안 보이면 null */
const placeOf = (box, i) => (i == null ? null : places(box, i)[0] ?? null);

/** 그림(svg)이 칸 안에서 놓인 자리와 크기 */
function frame(box) {
  const b = box.getBoundingClientRect();
  const s = svgOf(box).getBoundingClientRect();
  return { left: s.left - b.left - box.clientLeft, top: s.top - b.top - box.clientTop, W: s.width, H: s.height };
}

/** 가지 i 가 보이게 그 가지와 위의 가지들을 펼친다 */
async function unfold(box, i) {
  const all = walk(box);
  let any = false;
  for (let x = all.find((y) => y.d.payload.i === i); x; x = all.find((y) => y.d === x.parent)) if (x.d.payload.fold) {
    x.d.payload = { ...x.d.payload, fold: 0 };
    any = true;
  }
  if (!any) return;
  box.level = null;
  box.auto = false;
  await refold(box);
}

/** 나무 → Markmap 의 {content, payload, children} */
function build(box, saved) {
  const names = new Set(box.keys);
  let heads = -1;   // 가지 색은 큰 절마다 — 절에 들지 않는 글(머리글·각주)은 회색
  const kids = box.tree.children;
  const color = (node) => (node.kind === 'head' || !kids.some((x) => x.kind === 'head') && node.kind === 'item' ? (heads += 1) : -1);
  const step = (node, pos, depth, b) => {
    const key = box.keys[node.i];
    let fold = false;
    if (depth && node.children.length) {
      const old = saved?.fold.has(key) ? key : saved?.at.get(pos);
      if (old != null && (old === key || !names.has(old))) fold = saved.fold.get(old);
      else if (saved?.level != null) fold = depth >= saved.level;
    }
    return { content: content(box, node, depth, b), payload: { i: node.i, fold: fold ? 1 : 0, d: depth, b }, children: node.children.map((c, i) => step(c, `${pos}/${i}`, depth + 1, depth ? b : color(c))) };
  };
  return step(box.tree, '', 0, -1);
}

// ---- 자리와 크기 ----------------------------------------------------------------------------------

const d3 = () => /** @type {any} */ (window).d3;
const svgOf = (box) => /** @type {SVGSVGElement} */ (box.querySelector('svg.dm-svg'));
const sizeOf = (box) => { const s = svgOf(box); return { W: s.clientWidth, H: s.clientHeight }; };
const viewOf = (box) => d3().zoomTransform(svgOf(box));

/** smooth: 옮기는 시간 (ms), true 면 220, false 면 바로 */
function moveTo(box, { x, y, k }, smooth = /** @type {boolean | number} */ (true)) {
  const svg = d3().select(svgOf(box));
  const to = d3().zoomIdentity.translate(x, y).scale(k);
  svg.interrupt();
  if (smooth) svg.transition().duration(smooth === true ? 220 : smooth).call(box.mm.zoom.transform, to);
  else svg.call(box.mm.zoom.transform, to);
  box.goal = { x, y, k };
  showScale(box, k);
}

/** 막대의 배율 */
function showScale(box, k) {
  box.querySelector('.dm-scale').textContent = `${Math.round(k * 100)}%`;
}

/** 다 보이게 하는 배율 */
function fitScale(box) {
  const { W, H } = sizeOf(box);
  const { x1, y1, x2, y2 } = box.mm.state.rect;
  return W && H && x2 > x1 && y2 > y1 ? Math.min((W * FIT) / (x2 - x1), (H * FIT) / (y2 - y1)) : 0;
}

/** 전체를 놓는다 — 들어가면 가운데에, 글이 너무 작아지면 읽히는 크기로 두고 가운데 가지를 왼쪽에. all: 글이 작아져도 다 보이게 ('맞추기') */
function arrange(box, { all = false, smooth = true, min = MIN_SCALE } = {}) {
  const fit = fitScale(box);
  if (!fit) return;
  const { W, H } = sizeOf(box);
  const { x1, y1, x2, y2 } = box.mm.state.rect;
  const k = Math.min(MAX_SCALE, all ? fit : Math.max(min, fit));
  const root = box.mm.state.data.state.rect;
  const wide = (x2 - x1) * k > W;
  const tall = (y2 - y1) * k > H;
  box.touched = false;
  box.lastSize = `${W}x${H}`;
  moveTo(box, { k, x: wide ? PAD - x1 * k : (W - (x1 + x2) * k) / 2, y: tall ? H / 2 - (root.y + root.height / 2) * k : (H - (y1 + y2) * k) / 2 }, smooth);
  if (!all && box.sel && (wide || tall)) reveal(box, box.sel, { smooth });
}

/** 다시 그린 뒤에도 그 가지가 화면의 같은 자리에 있게 (전체가 한 화면에 들지 않을 때) */
function holdAt(box, i, { sx, sy }) {
  const at = dataOf(box, i)?.d.state?.rect;
  if (!at) return;
  const { k } = box.goal ?? viewOf(box);
  moveTo(box, { k, x: sx - at.x * k, y: sy - at.y * k });
}

/** 그 가지가 보이게 옮긴다 (배율은 그대로). kids: 펼친 아래 가지들도 들어가는 만큼 */
function reveal(box, i, { kids = false, smooth = true } = {}) {
  const at = dataOf(box, i)?.d;
  if (!at) return;
  const { W, H } = sizeOf(box);
  if (!W || !H) return;
  const { x, y, k } = box.goal ?? viewOf(box);
  const own = at.state.rect;
  let [x1, y1, x2, y2] = [own.x, own.y, own.x + own.width, own.y + own.height];
  if (kids && !at.payload.fold) for (const c of at.children) {
    const r = c.state.rect;
    [x1, y1, x2, y2] = [Math.min(x1, r.x), Math.min(y1, r.y), Math.max(x2, r.x + r.width), Math.max(y2, r.y + r.height)];
  }
  /** 한 축에서 옮길 만큼 — 다 들지 않으면 그 가지 자신이 먼저 */
  const shift = (a, b, ownA, ownB, off, size) => {
    const [lo, hi] = [a * k + off, b * k + off];
    let by = lo < PAD ? PAD - lo : hi > size - PAD ? size - PAD - hi : 0;
    if (ownA * k + off + by < PAD) by = PAD - ownA * k - off;
    else if (ownB * k + off + by > size - PAD) by = Math.max(size - PAD - ownB * k - off, PAD - ownA * k - off);
    return by;
  };
  const dx = shift(x1, x2, own.x, own.x + own.width, x, W);
  const dy = shift(y1, y2, own.y, own.y + own.height, y, H);
  if (Math.abs(dx) > 1 || Math.abs(dy) > 1) moveTo(box, { x: x + dx, y: y + dy, k }, smooth);
}

/** 손으로 옮기기 (Shift+휠·가지를 끌다 가장자리에 닿았을 때) — 마인드맵이 화면 밖으로 다 나가지는 않게 */
function panBy(box, dx, dy) {
  const { W, H } = sizeOf(box);
  const { x, y, k } = box.goal ?? viewOf(box);
  const r = box.mm.state.rect;
  const keep = 90;
  const nx = Math.min(W - keep - r.x1 * k, Math.max(keep - r.x2 * k, x + dx));
  const ny = Math.min(H - keep - r.y1 * k, Math.max(keep - r.y2 * k, y + dy));
  box.touched = true;
  moveTo(box, { x: nx, y: ny, k }, false);
}

/** 한 단계 크게(1) · 작게(-1), 0 이면 100% — 화면 가운데를 두고 */
function zoomBy(box, dir) {
  const { W, H } = sizeOf(box);
  const now = box.goal ?? viewOf(box);
  box.touched = true;
  moveTo(box, zoomAt(now, dir ? stepFrom(now.k, dir) : 1, W / 2, H / 2), STEP_MS);
}

/** 휠만으로 확대하는 자리인지 — 옆으로 미는 휠(Shift·터치패드)과 저마다 스크롤하는 곳(카드·스타일 목록·긴 글 칸)은 아니다 */
function wheelZooms(e) {
  if (e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return false;
  const el = /** @type {HTMLElement} */ (e.target);
  if (el.closest('.dm-card, .dm-looks')) return false;
  const text = el.closest('textarea');
  return !text || text.scrollHeight <= text.clientHeight + 1;
}

// ---- 펼치는 수준 ----------------------------------------------------------------------------------

/** 아래 가지가 있는 가장 깊은 수준 — 모두 펼친 것과 같은 수준은 단추를 두지 않는다 */
const depthOf = (box) => walk(box).reduce((max, x) => (x.d.children.length ? Math.max(max, x.depth) : max), 0);

function foldTo(box, level) {
  for (const { d, depth } of walk(box)) if (d.children.length) d.payload = { ...d.payload, fold: level != null && depth && depth >= level ? 1 : 0 };
  box.level = level;
}

/** 지금 접고 펼친 꼴이 어느 수준과 같은지 — 숫자, 모두 펼쳤으면 'all', 아니면 '' */
function levelNow(box) {
  const list = walk(box).filter((x) => x.depth && x.d.children.length);
  if (list.every((x) => !x.d.payload.fold)) return 'all';
  const level = Math.min(...list.filter((x) => x.d.payload.fold).map((x) => x.depth));
  return list.every((x) => !!x.d.payload.fold === x.depth >= level) ? String(level) : '';
}

function drawTools(box) {
  const max = depthOf(box);
  const now = levelNow(box);
  const btn = (id, label, tip) => html`<button type="button" class="dm-lv" data-dm-level="${id}" aria-pressed="${now === String(id)}" title="${tip}">${label}</button>`;
  const levels = Array.from({ length: Math.min(max, 3) }, (_, i) => i + 1).filter((n) => n <= max);
  setHtml(box.querySelector('.dm-levels'), levels.length
    ? [html`<span class="dm-soft">${t('펼치기')}</span>`, levels.map((n) => btn(n, n, t('{n}수준까지만 펼치기', { n }))), btn('all', t('모두'), t('모두 펼치기'))] : '');
}

/** 그린 뒤 — 표시를 다시 단다 (펼치면 가지의 요소가 새로 생긴다) */
function paint(box) {
  const shown = new Map(visible(box).map((x) => [x.d.payload.i, x.d]));
  for (const el of box.querySelectorAll('.dm-n[data-i]')) {
    const d = shown.get(Number(el.dataset.i));
    const gone = d !== /** @type {any} */ (el.closest('g.markmap-node'))?.__data__;   // 접거나 옮겨 사라지는 중인 옛 가지 — 새 가지와 번호가 겹친다
    el.classList.toggle('dm-gone', gone);
    el.classList.toggle('sel', !gone && Number(el.dataset.i) === box.sel);
    el.setAttribute('aria-selected', String(!gone && Number(el.dataset.i) === box.sel));
    if (d?.children.length) el.setAttribute('aria-expanded', String(!d.payload.fold));
  }
  box.setAttribute('aria-activedescendant', box.sel == null ? '' : `${box.id}-${box.sel}`);
  drawTools(box);
  placeEditor(box);
}

/** 접고 펼친 뒤 다시 그린다 */
async function refold(box, from = null) {
  saveFolds(box);
  await box.mm.renderData(from ?? undefined);
  if (box.isConnected) paint(box);
}

async function setLevel(box, level) {
  box.auto = false;
  foldTo(box, level);
  await refold(box);
  box.sel = nearest(box, box.sel);
  paint(box);
  arrange(box);
}

async function toggle(box, i, { all = false, open = null } = {}) {
  const at = dataOf(box, i)?.d;
  if (!at?.children.length) return;
  const fold = (open == null ? !at.payload.fold : !open) ? 1 : 0;
  const step = (d) => {
    d.payload = { ...d.payload, fold: d === at || d.children.length ? fold : 0 };
    if (all) d.children.forEach(step);
  };
  step(at);
  box.level = null;
  box.auto = false;
  await refold(box, at);
  if (box.sel !== i && nearest(box, box.sel) !== box.sel) select(box, i);   // 고른 가지가 접힌 속으로 — 접은 가지를 고른다
  reveal(box, i, { kids: true });
}

// ---- 고른 가지 ------------------------------------------------------------------------------------

/** 가지 i 가 접혀 안 보이면 보이는 가장 가까운 위 가지 */
function nearest(box, i) {
  if (i == null) return null;
  const all = walk(box);
  const at = all.find((x) => x.d.payload.i === i);
  if (!at) return null;
  let out = at.d;
  for (let p = at.parent, d = at.d; p; d = p, p = all.find((x) => x.d === d)?.parent) if (p.payload.fold) out = p;
  return out.payload.i;
}

/** 가지를 고른다. card: 마인드맵만 볼 때 실제 모습의 카드 */
function select(box, i, { card = false, smooth = true } = {}) {
  if (i == null) return;
  box.sel = nearest(box, i);
  paint(box);
  reveal(box, box.sel, { smooth });
  if (card) showCard(box, box.nodes[i]);
  else closeCard(box);
}

/** 가지의 글로 — 현재 줄을 그 줄로 옮기고 보이게 한다. 제목은 위쪽에, 표·차트는 다 보이게 */
function leadDoc(box, node) {
  const { pane } = box;
  if (pane !== S.pane) return;
  const sc = pane.scroller;
  box.leading = true;
  try {
    if (node.kind === 'notes') {
      pane.view.querySelector('.footnotes')?.scrollIntoView({ block: 'nearest' });
      return;
    }
    if (node.kind === 'root' && node.a <= 1) sc.scrollTop = 0;
    const el = node.kind === 'root' ? null : blockOfLine(pane.view, node.at ?? node.a) ?? blockOfLine(pane.view, node.b);
    const whole = el && (EXHIBITS.has(node.kind) ? el.closest('.lec-exhibit') ?? el : el);
    if (whole) {
      revealAt(node.at ?? node.a);
      unfoldTo(whole);   // 접힌 절이면 편다
      const r = whole.getBoundingClientRect();
      const v = sc.getBoundingClientRect();
      if (node.kind === 'head' || r.height > v.height - 60) sc.scrollTop += r.top - v.top - 28;
      else if (r.top < v.top + 24 || r.bottom > v.bottom - 24) sc.scrollTop += r.top - v.top - (v.height - r.height) / 2;
    }
    followLine(node.at || node.a || 1);
  } finally {
    requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(() => { box.leading = false; })));   // 'reveal' 이 두 프레임 뒤에 현재 줄을 정한다
  }
}

/** 문서의 현재 줄이 바뀌었다 — 그 줄의 가지를 표시한다 */
function follow(pane, line) {
  const box = pane?.docmap?.box;
  if (!box?.tree || box.leading || !box.mm?.state?.data) return;
  const node = nodeAtLine(box.tree, line);
  const i = nearest(box, node.i);
  if (i !== box.sel) select(box, node.i);
}

// ---- 카드 -----------------------------------------------------------------------------------------

function closeCard(box) {
  const card = box.querySelector('.dm-card');
  if (!card || card.hidden) return false;
  card.hidden = true;
  setHtml(card.querySelector('.dm-card-body'), '');
  return true;
}

/** 표·차트·줄인 글의 실제 모습 — 문서에 그려진 것을 그대로 옮겨 온다 */
function showCard(box, node) {
  const { view } = box.pane;
  const el = box.querySelector(`.dm-n[data-i="${node.i}"]`);
  const wants = EXHIBITS.has(node.kind) || node.kind === 'notes' || el?.hasAttribute('data-more') || ['box', 'quote', 'textbox'].includes(node.kind);
  if (!wants || docMapMode(box.pane) !== 'map') {
    closeCard(box);
    return;
  }
  let els = [];
  if (node.kind === 'notes') els = [view.querySelector('.footnotes')];
  else if (node.kind === 'textbox') els = [boxOf(view, node)];
  else {
    const seen = new Set();
    for (let n = node.a; n <= node.b; n++) {   // 캡션·몸체·자료 줄의 블록들
      const at = blockOfLine(view, n);
      const top = at?.closest('.lec-exhibit') ?? at?.closest('.table-wrap, .code-block, blockquote') ?? at;
      if (top && ![...seen].some((x) => x.contains(top))) seen.add(top);
    }
    els = [...seen].filter((x) => ![...seen].some((y) => y !== x && y.contains(x)));
    if (els.length === 1 && EXHIBITS.has(node.kind) && !els[0].matches('.lec-exhibit')) els = partNodes(els[0].querySelector('table, img, pre') ?? els[0]);
    if (node.kind === 'item') els = els.map((x) => ownText(x));
  }
  els = els.filter(Boolean);
  if (!els.length) {
    closeCard(box);
    return;
  }
  const card = box.querySelector('.dm-card');
  const body = card.querySelector('.dm-card-body');
  body.className = `dm-card-body ${view.className.replace(/\blec-(?!marp)\S+/g, '')}`;
  body.replaceChildren(...els.map((x) => {
    const copy = /** @type {HTMLElement} */ (x.cloneNode(true));
    for (const c of [copy, ...copy.querySelectorAll('[id]')]) if (!c.closest('svg')) c.removeAttribute('id');   // 문서의 절 링크가 이 사본으로 오지 않게 (svg 안의 id 는 그림이 쓴다)
    for (const c of [copy, ...copy.querySelectorAll('[data-lines]')]) c.removeAttribute('data-lines');
    for (const c of copy.querySelectorAll('.footnote-backref')) c.remove();
    if (copy.matches('.lec-textbox')) {   // 접어 둔 박스글도 카드에서는 편 채로
      copy.classList.remove('lec-textbox-folded');
      copy.querySelector('.lec-textbox-fold')?.remove();
    }
    return copy;
  }));
  card.querySelector('.dm-card-where').textContent = node.kind === 'notes' ? t('각주') : [nameOf(node.kind), lineText(node.kind === 'textbox' && els[0] ? { a: node.a, b: Number(els[0].dataset.lines.split('-')[1]) } : node)].filter(Boolean).join(' · ');
  card.hidden = false;
  body.scrollTop = 0;
  if (box.sel != null) requestAnimationFrame(() => clearOfCard(box));
}

const lineText = (node) => (node.a === node.b ? t('{a}행', { a: node.a }) : t('{a}~{b}행', { a: node.a, b: node.b }));

/** 박스글 가지의 상자 — 여는 줄이 같은 것 */
const boxOf = (view, node) => [...view.querySelectorAll('aside.lec-textbox')].find((x) => Number(/** @type {HTMLElement} */ (x).dataset.lines?.split('-')[0]) === node.a) ?? null;

/** 목록 항목의 자기 글만 — 하위 목록은 빼고 */
function ownText(li) {
  const item = li.closest('li') ?? li;
  if (item.tagName !== 'LI') return li;
  const p = document.createElement('p');
  for (const c of item.childNodes) if (!(c instanceof HTMLElement && c.matches('ul, ol'))) p.append(c.cloneNode(true));
  return p;
}

/** 카드에 가린 가지를 카드 위로 */
function clearOfCard(box) {
  const card = box.querySelector('.dm-card');
  const el = box.querySelector(`.dm-n[data-i="${box.sel}"]`);
  if (!el || card.hidden) return;
  const under = el.getBoundingClientRect().bottom - card.getBoundingClientRect().top + 14;
  if (under > 0) {
    const { x, y, k } = box.goal ?? viewOf(box);
    moveTo(box, { x, y: y - under, k });
  }
}

// ---- 하는 일 --------------------------------------------------------------------------------------

/** 가지의 글로 간다 — 마인드맵만 보고 있으면 나란히로. edit: 그 줄을 고친다 (한 줄 편집) */
async function toText(box, node, { edit = false } = {}) {
  const { pane } = box;
  if (docMapMode(pane) === 'map') setMode(pane, 'split');
  leadDoc(box, node);
  pane.scroller.focus({ preventScroll: true });
  if (!edit) return;
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  if (pane === S.pane && pane.source?.path === box.dataset.path) editHere();
}

const rangeOf = (box, node) => /** @type {[number, number]} */ (node.kind === 'root' ? [1, box.pane.source.lines.length] : [node.a, node.end]);
const refOf = (box, node) => lineRef(box.dataset.path, rangeOf(box, node));

async function copyRef(box, node) {
  if (await copyText(refOf(box, node))) toast(t('복사했습니다: {what}', { what: refOf(box, node) }));
}

function menu(box, i, x, y) {
  const node = box.nodes[i];
  const d = dataOf(box, i)?.d;
  if (!node || !d) return;
  const kids = d.children.length > 0;
  const ref = refOf(box, node);
  showMenu(x, y, /** @type {any[]} */ ([
    { header: `${nameOf(node.kind) || (node.kind === 'head' ? t('절') : node.kind === 'item' ? t('항목') : node.kind === 'para' ? t('문단') : t('문서'))} · ${lineText({ a: rangeOf(box, node)[0], b: rangeOf(box, node)[1] })}` },
    ...mapEditItems(box, i, () => toText(box, node, { edit: true })),
    ...(node.kind === 'notes' ? [] : ['-']), { label: t('글에서 보기'), action: () => toText(box, node) },
    ...(kids ? ['-', { label: d.payload.fold ? t('펼치기') : t('접기'), hint: 'Space', action: () => toggle(box, i) },
      ...(d.children.some((c) => c.children.length) ? [{ label: t('아래까지 모두 펼치기'), hint: 'Shift+Space', action: () => toggle(box, i, { all: true, open: true }) }] : [])] : []),
    '-', sendItem(`${ref} `, { hint: 'Shift+→', tip: t('{ref} — 최근에 쓴 터미널에 (Enter 는 누르지 않음)', { ref }) }),
    { label: t('위치 복사'), hint: 'Shift+←', tip: ref, action: () => copyRef(box, node) },
  ]));
}

/** 화살표가 갈 가지 — 오른쪽은 아래 가지, 왼쪽은 위 가지, 위아래는 같은 수준에서 바로 위·아래에 보이는 것 (끝이면 다른 수준이라도) */
function neighbor(box, key) {
  const list = visible(box);
  const at = list.find((x) => x.d.payload.i === box.sel);
  if (!at) return 0;
  const mid = (d) => d.state.rect.y + d.state.rect.height / 2;
  const near = (cands, y) => cands.reduce((best, x) => (!best || Math.abs(mid(x.d) - y) < Math.abs(mid(best.d) - y) ? x : best), null)?.d.payload.i ?? null;
  if (key === 'ArrowLeft') return at.parent?.payload.i ?? null;
  if (key === 'ArrowRight') return at.d.payload.fold ? null : near(list.filter((x) => x.parent === at.d), mid(at.d));
  const dir = key === 'ArrowDown' ? 1 : -1;
  const past = list.filter((x) => (mid(x.d) - mid(at.d)) * dir > 0.5);
  return near(past.filter((x) => x.depth === at.depth), mid(at.d)) ?? near(past.filter((x) => x.depth > at.depth), mid(at.d));
}

function onKey(box, e) {
  const el = /** @type {HTMLElement} */ (e.target);
  const mod = e.ctrlKey || e.metaKey;
  if (el.closest('.dm-looks')) {
    looksKey(box, e);
    return;
  }
  if (el.closest('.dm-edit')) return;   // 글을 쓰는 칸은 칸대로
  if (el.closest('.dm-tools, .dm-card') && e.key !== 'Escape') return;   // 단추는 단추대로
  const node = box.nodes[box.sel ?? 0];
  const plain = !mod && !e.altKey;
  let done = true;
  if (mapEditKey(box, e)) {   // 고치는 키 (D264)
    e.preventDefault();
    e.stopPropagation();
    return;
  }
  if (plain && !e.shiftKey && ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.key)) {
    if (e.key === 'ArrowRight' && dataOf(box, node.i)?.d.payload.fold) toggle(box, node.i);
    else {
      const to = neighbor(box, e.key);
      if (to != null) pick(box, to);
    }
  } else if (plain && e.key === 'Home') pick(box, 0);
  else if (plain && e.key === ' ') toggle(box, node.i, e.shiftKey ? { all: true, open: true } : {});
  else if (plain && !e.shiftKey && (e.key === 'Enter' || e.key === 'F2')) {
    if (node.kind !== 'notes' && node.a) toText(box, node, { edit: true });
  } else if (plain && e.shiftKey && e.key === 'ArrowRight') emit('term-paste', `${refOf(box, node)} `);
  else if (plain && e.shiftKey && e.key === 'ArrowLeft') copyRef(box, node);
  else if (plain && (e.key === '+' || e.key === '=')) zoomBy(box, 1);
  else if (plain && e.key === '-') zoomBy(box, -1);
  else if (plain && e.key === '0') arrange(box, { all: true });
  else if (plain && !e.shiftKey && e.code === 'KeyS') openLooks(box, true);
  else if (e.key === 'ContextMenu' || (e.key === 'F10' && e.shiftKey && plain)) {
    const r = box.querySelector(`.dm-n[data-i="${node.i}"]`)?.getBoundingClientRect() ?? box.getBoundingClientRect();
    menu(box, node.i, r.left + 12, r.bottom + 4);
  } else if (e.key === 'Escape' && plain) done = openLooks(box, false) || closeCard(box);
  else done = false;
  if (!done) return;
  e.preventDefault();
  e.stopPropagation();   // 문서의 키(현재 줄 옮기기·지우기)로 가지 않게
}

/** 사람이 마인드맵에서 가지를 골랐다 — 글도 그 줄로 */
function pick(box, i) {
  select(box, i, { card: true });
  leadDoc(box, box.nodes[i]);
}

/** mapedit.js 에 주는 것 — 서로 부르지 않게 */
const FOR_EDIT = {
  walk, nearest, select, reveal, unfold, closeCard, panBy, placeOf, frame, lead: leadDoc, svg: svgOf,
  shown: places,
  isShown: (box, i) => visible(box).some((x) => x.d.payload.i === i),
  isFolded: (box, i) => !!dataOf(box, i)?.d.payload.fold,
};

// ---- 그리기 ---------------------------------------------------------------------------------------

function makeBox(pane, path) {
  const box = /** @type {any} */ (document.createElement('div'));
  boxes += 1;
  box.id = `lec-docmap-${boxes}`;
  box.className = 'lec-docmap';
  box.dataset.path = path;
  box.pane = pane;
  box.level = null;
  box.auto = true;   // 펼친 정도를 저절로 정했다 — 사람이 접고 펼치면 그대로 둔다
  box.sel = null;
  box.tabIndex = 0;
  box.setAttribute('role', 'tree');
  box.setAttribute('aria-label', t('마인드맵'));
  setHtml(box, html`<div class="dm-grip" role="separator" title="${t('끌어서 폭 조절 (두 번 누르면 반반)')}"></div>
    <div class="dm-tools"><span class="dm-levels" role="group" aria-label="${t('펼치기')}"></span><span class="dm-hint"></span><span class="tb-spacer"></span>
      <button type="button" class="text-btn dm-looks-btn" data-dm-act="looks" aria-expanded="false" aria-haspopup="listbox" title="${t('마인드맵 스타일 (S)')}" aria-label="${t('마인드맵 스타일')}"><svg><use href="#i-style"/></svg><span></span></button>
      <button type="button" class="icon-btn small" data-dm-act="out" title="${t('작게 (−, 휠)')}" aria-label="${t('작게')}"><svg><use href="#i-minus"/></svg></button>
      <button type="button" class="text-btn dm-scale" data-dm-act="real" title="${t('100% 로 되돌리기')}"></button>
      <button type="button" class="icon-btn small" data-dm-act="in" title="${t('크게 (+, 휠)')}" aria-label="${t('크게')}"><svg><use href="#i-plus"/></svg></button>
      <button type="button" class="text-btn" data-dm-act="fit" title="${t('마인드맵 전체가 보이게 (0)')}">${t('맞추기')}</button></div>
    <div class="dm-looks" hidden></div>
    <svg class="dm-svg"></svg>
    <div class="dm-card" hidden><div class="dm-card-head"><span class="dm-card-where"></span><span class="tb-spacer"></span>
      <button type="button" class="text-btn" data-dm-act="text">${t('글에서 보기')}</button>
      <button type="button" class="icon-btn small" data-dm-act="card" title="${t('닫기 (Esc)')}" aria-label="${t('닫기')}"><svg><use href="#i-close"/></svg></button></div>
      <div class="dm-card-body"></div></div>`);
  box.addEventListener('keydown', (e) => onKey(box, e));
  bindMapEdit(box, FOR_EDIT);
  box.addEventListener('click', (e) => {
    const el = /** @type {HTMLElement} */ (e.target);
    if (box.dragged || el.closest('.dm-edit')) return;   // 가지를 끌어다 놓았다 · 글을 쓰는 칸
    const act = /** @type {HTMLElement | null} */ (el.closest('[data-dm-act]'))?.dataset.dmAct;
    const look = /** @type {HTMLElement | null} */ (el.closest('[data-dm-look]'))?.dataset.dmLook;
    if (act === 'looks') {
      openLooks(box);
      return;
    }
    if (el.closest('.dm-looks')) {
      if (look) setLook(Number(look));
      return;
    }
    openLooks(box, false);
    const level = /** @type {HTMLElement | null} */ (el.closest('[data-dm-level]'))?.dataset.dmLevel;
    if (level) setLevel(box, level === 'all' ? null : Number(level));
    else if (act === 'fit') arrange(box, { all: true });
    else if (act === 'in' || act === 'out' || act === 'real') zoomBy(box, act === 'in' ? 1 : act === 'out' ? -1 : 0);
    else if (act === 'card') closeCard(box);
    else if (act === 'text') toText(box, box.nodes[box.sel ?? 0]);
    else if (el.closest('.dm-card')) {
      if (el.closest('a')) e.preventDefault();   // 카드는 보기만 — 링크는 글에서
    } else {
      const n = /** @type {HTMLElement | null} */ (el.closest('.dm-n[data-i]'));
      if (n) pick(box, Number(n.dataset.i));
    }
    if (level || act === 'fit' || act === 'in' || act === 'out' || act === 'real' || act === 'card') box.focus({ preventScroll: true });
  });
  box.addEventListener('contextmenu', (e) => {
    const n = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.dm-n[data-i]'));
    if (/** @type {HTMLElement} */ (e.target).closest('.dm-edit')) return;   // 글을 쓰는 칸은 브라우저의 메뉴대로
    e.preventDefault();
    e.stopPropagation();   // 문서의 우클릭 메뉴가 뜨지 않게
    openLooks(box, false);
    if (!n) {   // 빈 곳
      showMenu(e.clientX, e.clientY, [
        { label: t('마인드맵 스타일…'), hint: 'S', action: () => openLooks(box, true) },
        { label: t('모두 펼치기'), action: () => setLevel(box, null) },
        { label: t('맞추기'), hint: '0', action: () => arrange(box, { all: true }) },
      ]);
      return;
    }
    select(box, Number(n.dataset.i));
    menu(box, Number(n.dataset.i), e.clientX, e.clientY);
  });
  const svg = svgOf(box);
  svg.addEventListener('wheel', (e) => {
    if (e.ctrlKey || wheelZooms(e)) return;   // 확대 (bindWheelZoom)
    e.stopPropagation();
    if (!box.mm?.state?.data) return;
    e.preventDefault();
    const unit = e.deltaMode === 1 ? 32 : 1;
    const [dx, dy] = e.shiftKey && !e.deltaX ? [e.deltaY, 0] : [e.deltaX, e.deltaY];
    panBy(box, -dx * unit, -dy * unit);
  }, { passive: false });
  bindWheelZoom(box, { svg: () => svg, view: () => (box.mm?.state?.data ? box.goal ?? viewOf(box) : null), go: (to, ms) => { box.touched = true; moveTo(box, to, ms); }, plain: wheelZooms });
  bindGrip(box);
  live.add(box);
  return box;
}

/** 경계를 끌어 글과 마인드맵의 몫을 바꾼다 */
function bindGrip(box) {
  const grip = /** @type {HTMLElement} */ (box.querySelector('.dm-grip'));
  grip.addEventListener('pointerdown', (e) => {
    if (e.button) return;
    e.preventDefault();
    grip.setPointerCapture(e.pointerId);
    const { el } = box.pane;
    const below = el.classList.contains('dm-below');
    const share = (ev) => {
      const r = el.getBoundingClientRect();
      const v = below ? (r.bottom - ev.clientY) / r.height : (r.right - ev.clientX) / r.width;
      return Math.round(Math.min(0.8, Math.max(0.2, v)) * 1000) / 1000;
    };
    const root = document.documentElement;
    const move = (ev) => el.style.setProperty('--dm-share', String(share(ev)));
    const up = (ev) => {
      grip.removeEventListener('pointermove', move);
      grip.removeEventListener('pointerup', up);
      root.classList.remove(below ? 'resizing-rows' : 'resizing');
      saveConfig({ docmap_width: share(ev) });
      applyShare();
    };
    root.classList.add(below ? 'resizing-rows' : 'resizing');
    grip.addEventListener('pointermove', move);
    grip.addEventListener('pointerup', up);
  });
  grip.addEventListener('dblclick', () => {
    saveConfig({ docmap_width: RATIO });
    applyShare();
  });
}

function applyShare() {
  const v = Number(S.config.docmap_width) || RATIO;
  for (const pane of S.panes) pane.el.style.setProperty('--dm-share', String(Math.min(0.8, Math.max(0.2, v))));
}

function drop(box) {
  closeEditor(box, true);   // 쓰던 글은 저장한다 (문서 탭을 바꾸거나 닫을 때)
  live.delete(box);
  box.watch?.disconnect();
  if (box.mm) {
    d3()?.select(svgOf(box)).interrupt();   // 떼어 낸 svg 에서 전환이 돌지 않게
    box.mm.destroy();
  }
  box.remove();
  if (box.pane.docmap?.box === box) box.pane.docmap.box = null;
}

/** Markmap 의 옵션 — setOptions 는 zoom 을 다시 걸어 두 번 눌러 확대하기가 되살아난다 */
const tune = (box, opts) => { box.mm.options = { ...box.mm.options, ...opts }; };

/** 칸의 문서를 마인드맵에 그린다. box.drawing 이 끝나면 box.lines 가 그린 원문이다 (고치는 일은 그것을 기다린다 — mapedit.js) */
function draw(box, opts) {
  const job = drawNow(box, opts);
  box.drawing = job.catch(() => null);
  return job;
}

/** 같은 나무·같은 스타일이면 그대로 */
async function drawNow(box, { fresh = false } = {}) {
  const { pane } = box;
  const { path } = box.dataset;
  const { lines } = pane.source;
  const tree = docTree(lines, { name: basename(path).replace(/\.(md|markdown)$/i, '') });
  const look = mapLook(mapStyle(), schemeOf(lines));   // 문서 스타일·색 조합이 바뀌어도 다시 그린다
  const shape = JSON.stringify(tree);
  const key = `${shape}\n${look.sig}`;
  if (box.key === key && !fresh) {
    if (box.lines) box.lines = lines;   // 가지의 줄은 그대로인데 표의 값 등이 바뀌었다
    return;
  }
  const restyle = box.shape === shape;   // 글은 그대로 — 고른 가지·접고 펼친 것·카드를 두고 모양만
  const first = !box.key;
  if (!first && box.mm?.state?.data && !fresh) saveFolds(box);
  box.key = key;
  box.shape = shape;
  const oldKeys = box.keys;
  const old = box.sel;
  const stood = !first && old != null && box.mm?.state?.data ? placeOf(box, old) : null;   // 고른 가지가 있던 자리
  box.tree = tree;
  box.nodes = flatten(tree).map(({ node, parent }) => Object.defineProperty(node, 'up', { value: parent, configurable: true }));   // up 은 견주는 글(JSON)에 들지 않게
  box.keys = keysOf(tree);
  let Markmap;
  try {
    Markmap = await markmap();
  } catch (e) {
    const hint = box.querySelector('.dm-hint');
    hint.textContent = e.message;
    hint.classList.add('dm-bad');
    return;
  }
  if (!box.isConnected || box.key !== key) return;   // 불러오는 사이 칸이 바뀌었거나 더 새 글이 왔다
  if (!box.mm) start(box, Markmap);
  // 마인드맵에서 고친 것이면 접고 펼친 것·고른 가지를 번호로 잇는다 (옮긴 가지는 이름이 달라진다)
  const carry = box.carry && box.carry.kinds === box.nodes.map((n) => n.kind).join() ? box.carry : null;
  if (carry) stateOf(pane).folds.set(path, { fold: new Map([...carry.fold].map(([i, f]) => [box.keys[i], f])), at: new Map(), level: null, auto: box.auto });
  const saved = stateOf(pane).folds.get(path);
  if (first && saved) box.auto = saved.auto;
  const measured = box.auto && (first || !saved);   // 펼칠 만큼을 이 칸의 크기로 정한다 — 저절로 정한 것은 모양(나란히·마인드맵)을 바꿀 때마다 다시
  if (measured) box.classList.add('dm-settling');   // 재는 동안은 보이지 않게
  wear(box, look);
  if (!first && !restyle) {   // 고른 가지는 같은 이름의 것으로 — 글이 바뀌었으면 현재 줄로
    const same = old == null ? -1 : box.keys.indexOf(oldKeys?.[old]);
    box.sel = carry ? carry.sel : same >= 0 ? same : null;
    if (box.edit && !box.edit.wait) {   // 쓰는 칸은 그 가지를 따라간다. 새 가지의 칸은 새 글에서 센다
      const at = box.keys.indexOf(oldKeys?.[box.edit.show ?? box.edit.i]);
      if (at >= 0) Object.assign(box.edit, { show: at }, box.edit.where ? { i: at, lines } : {});
    }
    closeCard(box);
  }
  box.level = measured ? roomFor(tree) : saved?.level ?? null;
  tune(box, { duration: first || restyle ? 0 : 220 });
  await box.mm.setData(build(box, measured ? { fold: new Map(), at: new Map(), level: box.level } : saved));
  if (!box.isConnected || box.key !== key) return;
  if (measured) await settle(box);
  if (!box.isConnected || box.key !== key) return;
  if (box.sel == null || first) {
    const line = pane === S.pane ? hereLine() || pane.here?.line : pane.here?.line;
    box.sel = nearest(box, line && pane.scroller.scrollTop > 0 || pane.here?.path === path ? nodeAtLine(tree, line || 1).i : 0);
  }
  box.sel = nearest(box, box.sel) ?? 0;
  saveFolds(box);
  paint(box);
  const hold = carry?.hold ?? (stood && !restyle && box.keys[box.sel] === oldKeys?.[old] ? { ...stood, i: box.sel } : null);
  if (hold && (box.touched || fitScale(box) < MIN_SCALE)) {   // 한 화면에 들지 않으면 보던 자리를 지킨다 — 고칠 때마다 화면이 뛰지 않게
    holdAt(box, hold.i, hold);
    reveal(box, box.sel);
  } else if (first || !box.touched) arrange(box, { smooth: !first && !restyle, min: restyle ? MIN_SCALE - 0.1 : MIN_SCALE });   // 스타일만 바꿨으면 접고 펼친 것을 그대로 두고 조금 더 줄여서라도 다 보이게
  else if (restyle) reveal(box, box.sel);
  tune(box, { duration: 220 });
  box.classList.remove('dm-settling');
  box.lines = lines;
  placeEditor(box);
}

/** 칸의 크기가 바뀌었다 — 펼친 정도를 저절로 정해 두었으면 다시 정하고, 전체를 놓는다 */
async function relay(box) {
  if (box.auto) {
    await settle(box);
    if (!box.isConnected) return;
    box.sel = nearest(box, box.sel);
    saveFolds(box);
    paint(box);
  }
  arrange(box);
}

/** 저절로 펼칠 데까지 — 모두 펼쳐 읽히는 크기로 들어가면 모두, 아니면 한 수준씩 접는다 */
async function settle(box) {
  if (box.settling) {   // 재는 사이 크기나 글이 또 바뀌었다 — 한꺼번에 재면 서로 접은 것을 뒤집는다. 끝난 뒤 한 번 더
    box.again = true;
    await box.settling;
    return;
  }
  const { duration } = box.mm.options;
  tune(box, { duration: 0 });
  box.settling = (async () => {
    do {
      box.again = false;
      const most = roomFor(box.tree);
      foldTo(box, most);
      await box.mm.renderData();
      for (let level = (most ?? depthOf(box) + 1) - 1; level >= 1 && box.isConnected && !box.again && fitScale(box) && fitScale(box) < MIN_SCALE; level -= 1) {
        foldTo(box, level);
        await box.mm.renderData();
      }
    } while (box.again && box.isConnected);
  })();
  try {
    await box.settling;
  } finally {
    box.settling = null;
    tune(box, { duration });
  }
}

/** 재 보기 전에 접을 수준 — 끝에 보이는 가지가 MOST 를 넘으면 어느 화면에도 들어가지 않는다 (수천 줄을 모두 그려 보지 않게). 다 되면 null */
function roomFor(tree) {
  const ends = [];   // 수준마다 거기서 끝나는 가지와 이어지는 가지의 수
  const step = (node, depth) => {
    ends[depth] ??= { all: 0, leaf: 0 };
    ends[depth].all += 1;
    if (!node.children.length) ends[depth].leaf += 1;
    for (const c of node.children) step(c, depth + 1);
  };
  step(tree, 0);
  let leaf = 0;
  for (let d = 0; d < ends.length; d += 1) {
    if (d > 1 && leaf + ends[d].all > MOST) return d - 1;
    leaf += ends[d].leaf;
  }
  return null;
}

function start(box, Markmap) {
  const svg = svgOf(box);
  box.mm = Markmap.create(svg, { autoFit: false, duration: 0, zoom: true, pan: false, maxWidth: 340, spacingVertical: 7, spacingHorizontal: 44, paddingX: 6,
    initialExpandLevel: -1, color: (x) => box.look?.line(x.payload.d, x.payload.b) ?? LINE, lineWidth: (x) => box.look?.width(x.payload.d) ?? 1.5, fitRatio: FIT });
  box.mm.zoom.extent(() => [[0, 0], [svg.clientWidth || 1, svg.clientHeight || 1]]).scaleExtent([STEPS[0], STEPS.at(-1)]);
  box.mm.zoom.filter((e) => e.type !== 'wheel' && !e.button && !e.ctrlKey && !(e.type === 'mousedown' && grabbable(e.target)));   // 휠은 bindWheelZoom 이, 가지를 끌면 가지를 옮기고, 빈 곳을 끌면 마인드맵을 민다
  box.mm.zoom.on('zoom.edit', () => placeEditor(box));
  d3().select(svg).on('dblclick.zoom', null);   // 두 번 눌러 확대하지 않는다
  box.mm.zoom.on('zoom.lec', (e) => {
    if (!e.sourceEvent) return;
    box.touched = true;
    box.goal = null;
    showScale(box, e.transform.k);   // 터치 화면의 손가락 벌리기
  });
  box.mm.handleClick = (e, d) => toggle(box, d.payload.i, { all: e.ctrlKey });
  let timer = 0;
  box.watch = new ResizeObserver(() => {   // 칸의 크기가 바뀌면 다시 놓는다 — 사람이 옮기거나 확대한 뒤에는 고른 가지만 보이게
    clearTimeout(timer);
    timer = setTimeout(() => {
      const { W, H } = sizeOf(box);
      if (!box.isConnected || !W || !H || box.lastSize === `${W}x${H}` || !box.mm.state.data) return;
      box.lastSize = `${W}x${H}`;
      if (!box.touched) relay(box);
      else if (box.sel != null) reveal(box, box.sel);
    }, 120);
  });
  box.watch.observe(svg);
}

// ---- 마인드맵 스타일 (D263) -------------------------------------------------------------------------

/** 스타일의 바탕과 색을 입힌다 (가지의 색은 content 가, 선은 Markmap 이 look 에서) */
function wear(box, look) {
  const svg = svgOf(box);
  for (const k of Object.keys(box.look?.vars ?? {})) svg.style.removeProperty(k);
  for (const [k, v] of Object.entries(look.vars)) svg.style.setProperty(k, String(v));
  svg.dataset.look = look.key;
  svg.classList.toggle('dm-dots', look.dots);
  box.look = look;
  const btn = box.querySelector('[data-dm-act="looks"]');
  btn.querySelector('span').textContent = mapStyles()[look.n - 1].name;
  if (!looksOf(box).hidden) drawLooks(box);
}

const looksOf = (box) => /** @type {HTMLElement} */ (box.querySelector('.dm-looks'));

function drawLooks(box) {
  const now = mapStyle();
  const c = schemeOf(box.pane.source.lines);
  const focus = looksOf(box).contains(document.activeElement);
  const { scrollTop } = looksOf(box);
  setHtml(looksOf(box), [html`<div class="dm-looks-grid" role="listbox" aria-label="${t('마인드맵 스타일')}">${mapStyles().map((s) => html`<button type="button" role="option" class="dm-look" data-dm-look="${s.n}" aria-selected="${s.n === now}" tabindex="${s.n === now ? 0 : -1}" title="${s.tip}">${thumb(s.n, c)}<b>${s.name}</b></button>`)}</div>`,
    html`<p class="dm-looks-tip"><span>${mapStyles()[now - 1].tip}</span><small>${t('글꼴과 바탕은 문서 스타일을, 여러 색은 색 조합을 따릅니다. 문서는 바뀌지 않습니다')}</small></p>`]);
  looksOf(box).scrollTop = scrollTop;
  const on = /** @type {HTMLElement} */ (looksOf(box).querySelector('[aria-selected="true"]'));
  if (focus) on.focus({ preventScroll: true });
  on.scrollIntoView({ block: 'nearest' });   // 좁은 칸에서는 칸 안에서 굴린다
}

/** 고르는 칸을 열고 닫는다. 고르면 바로 바뀌고 칸은 열려 있다 — 견주어 보게 */
function openLooks(box, open = looksOf(box).hidden) {
  const el = looksOf(box);
  if (el.hidden === !open) return false;
  el.hidden = !open;
  box.querySelector('[data-dm-act="looks"]').setAttribute('aria-expanded', String(open));
  if (open) {
    drawLooks(box);
    /** @type {HTMLElement} */ (el.querySelector('[aria-selected="true"]')).focus();
  } else {
    if (el.contains(document.activeElement) || document.activeElement === document.body) box.focus({ preventScroll: true });
    setHtml(el, '');
  }
  return true;
}

function setLook(n) {
  if (n === mapStyle()) return;
  saveConfig({ docmap_style: n });
  restyleAll();
}

/** 보이는 마인드맵을 모두 고른 스타일로 */
function restyleAll() {
  for (const box of live) if (box.isConnected && pathOf(box.pane) === box.dataset.path) draw(box);
}

/** 고르는 칸의 키 — 화살표는 옆 스타일로(바로 입혀 본다), Enter·Esc 는 닫기 */
function looksKey(box, e) {
  const all = mapStyles().length;
  const grid = looksOf(box).querySelector('.dm-looks-grid');
  const cols = getComputedStyle(grid).gridTemplateColumns.split(' ').length;
  const by = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols, ArrowUp: -cols }[e.key];
  if (by) setLook(Math.min(all, Math.max(1, mapStyle() + by)));
  else if (e.key === 'Home' || e.key === 'End') setLook(e.key === 'Home' ? 1 : all);
  else if (e.key === 'Enter' || e.key === 'Escape' || e.key === ' ') openLooks(box, false);
  else return;
  e.preventDefault();
  e.stopPropagation();
}

// ---- 모양 바꾸기 ----------------------------------------------------------------------------------

/** 폭이 바뀌어도 읽던 곳이 그대로이게 — 칸 위쪽에 걸친 블록을 기억했다가 제자리로 */
function holdPlace(pane) {
  const sc = pane.scroller;
  const top = sc.getBoundingClientRect().top;
  const el = sc.scrollTop > 0 ? [...pane.view.children].find((x) => x.getBoundingClientRect().bottom > top + 4) : null;
  const off = el ? el.getBoundingClientRect().top - top : 0;
  return () => { if (el?.isConnected) sc.scrollTop += el.getBoundingClientRect().top - sc.getBoundingClientRect().top - Math.max(off, -40); };
}

/** 칸을 지금 모양대로 맞춘다 — 문서를 그린 뒤와 모양을 바꾼 뒤 */
function place(pane) {
  const mode = docMapMode(pane);
  const st = pane.docmap;
  const path = pathOf(pane);
  const wanted = !!mode && mode !== 'text';
  if (st?.box && (!wanted || st.box.dataset.path !== path)) drop(st.box);
  const cls = pane.el.classList;
  const was = cls.contains('dm-split');
  const back = was !== (mode === 'split') ? holdPlace(pane) : null;
  cls.toggle('dm-split', mode === 'split');
  cls.toggle('dm-map', mode === 'map');
  if (wanted) fitWidth(pane);
  pane.scroller.inert = mode === 'map' && !spreadOn();
  back?.();
  if (back) emit('view-moved', pane.view);
  if (!wanted) return;
  if (!st.box) {
    st.box = makeBox(pane, path);
    pane.el.append(st.box);
    applyShare();
  }
  draw(st.box);
}

const fitWidth = (pane) => pane.el.classList.toggle('dm-below', pane.el.clientWidth > 0 && pane.el.clientWidth < NARROW);

/** 칸의 모양을 바꾼다. keep: Alt+G 가 다음에 켤 모양으로도 (사람이 단추로 고른 것) */
export function setMode(pane, mode, { keep = false } = {}) {
  const path = pathOf(pane);
  if (!path || !MODES.includes(mode)) return false;
  const before = docMapMode(pane);
  if (before === mode) return true;
  stateOf(pane).modes.set(path, mode);
  const inMap = pane.docmap.box?.contains(document.activeElement);
  if (pane.docmap.box) closeCard(pane.docmap.box);
  place(pane);
  if (keep && mode !== 'text' && S.config.docmap !== mode) saveConfig({ docmap: mode });
  drawSwitch();
  if (pane !== S.pane || overlayOpen()) return true;
  if (mode === 'map') pane.docmap.box.focus({ preventScroll: true });
  else if (inMap && mode === 'text' || document.activeElement === document.body) pane.scroller.focus({ preventScroll: true });
  return true;
}

/** Alt+G — 글과 마인드맵(마지막에 고른 모양 — 나란히·마인드맵)을 오간다. 볼 수 없는 화면이면 까닭을 알린다 */
export function toggleDocMap() {
  const mode = docMapMode();
  if (!mode) {
    toast(t('마인드맵 보기는 Lectern 문서에서 씁니다 — 슬라이드·html·PDF·코드에는 없습니다'));
    return true;
  }
  return setMode(S.pane, mode !== 'text' ? 'text' : S.config.docmap === 'map' ? 'map' : 'split');
}

/** 마인드맵으로 초점을 (F6 — main.js). 보이는 마인드맵이 없으면 null */
export function docMapStop(pane = S.pane) {
  const box = pane?.docmap?.box;
  return box?.isConnected && !spreadOn() && !pane.editor ? { only: docMapMode(pane) === 'map', has: (el) => box.contains(el), go: () => box.focus({ preventScroll: true }) } : null;
}

/** 문서 탭 줄의 [글 · 나란히 · 마인드맵] — 볼 수 있는 문서일 때만 */
function drawSwitch() {
  const el = $('#lec-docmap-mode');
  const mode = docMapMode();
  el.hidden = !mode || spreadOn();
  for (const b of el.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.mode === mode));
}

export function initDocMap() {
  $('#lec-docmap-mode').addEventListener('click', (e) => {
    const btn = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('button[data-mode]'));
    if (btn) setMode(S.pane, btn.dataset.mode, { keep: true });
  });
  on('rendered', (pane) => {
    for (const box of live) if (!box.isConnected) drop(box);   // 닫힌 칸
    if (pane.docmap || docMapMode(pane)) place(pane);
    if (pane === S.pane) drawSwitch();
  });
  for (const ev of ['pane', 'view']) on(ev, drawSwitch);
  on('spread', () => {   // 모두 펼치기 중에는 글만 (app.css) — 끝나면 원래대로
    for (const pane of S.panes) if (pane.docmap?.box) pane.scroller.inert = !spreadOn() && docMapMode(pane) === 'map';
    drawSwitch();
  });
  on('here', ({ pane, line }) => follow(pane, line));
  // 글이 보여야 하는 일(찾기·한 줄 편집·넣기·지우기)을 시키면 나란히로 — 그 일을 하는 모듈(lineedit.js)보다 먼저 듣는다 (main.js 가 먼저 부른다)
  for (const ev of ['need-text', 'line-put', 'line-add', 'line-change-win', 'line-chars', 'line-delete']) on(ev, () => { if (docMapMode() === 'map') setMode(S.pane, 'split'); });
  on('config-follow', (keys) => {   // 다른 창에서 바꾼 스타일 (나란히의 폭은 창마다)
    if (keys.has('docmap_style')) restyleAll();
  });
  new ResizeObserver(() => { for (const pane of S.panes) if (pane.docmap?.box) fitWidth(pane); }).observe($('#lec-panes'));
}
