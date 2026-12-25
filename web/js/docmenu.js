// 문서 본문 우클릭 메뉴: 우클릭한 블록(제목·단락·목록 항목·표·그림·코드·다이어그램·수식)에 테두리를 그리고 복사 메뉴를 띄운다.
// 블록 밖(여백·문서 아래 빈 곳)을 누르면 문서 메뉴(경로 복사, 편집기로 열기, 모두 접기 등)를 띄운다.
// 하이라이트한 곳(장 하이라이트·줄 하이라이트 — spotlight.js) 안이면 그 범위의 선택 상자: Claude로 보내기, 위치·원문 복사, 담기 … (litMenu, D74·D75).
// 코드 화면에서도 하이라이트한 곳 안이면 같은 상자 (담기 없이).
//
// 원문 복사와 위치 복사는 markdown.js 가 블록마다 단 data-lines(원문 줄 범위)를 쓴다.
// md 문서의 블록·절·고른 글은 '담기'·'보내기…'(basket.js, D63·D65) — 표·그림·차트는 캡션과 '자료:' 줄도 함께.
// 코드 화면(codeview.js)에서는 줄 메뉴: 이 줄·고른 글 복사, Claude용 위치(@경로 12~20행), 편집기에서 이 줄 열기, 경로 복사, 전체 복사.
// 보기 전용: 클립보드에 복사하거나 다른 앱으로 열기만 하고, 파일을 만들거나 고치지 않는다 (D24 — 넣기는 편집 모드에서 사용자가 저장).

import { S, emit, on } from './store.js';
import { showMenu, menuGroups, moreItems } from './ui.js';
import { pathParts, renameItem } from './tree.js';
import { foldAll, foldLevel, hasFolds } from './fold.js';
import { spotlightItems, litAt, lightOn, releaseItem, sendLit, copyLitRef, copyLitSource, litOneLine, editHere, litSpan, hereLine } from './spotlight.js';
import { blockOfLine, isSubtitle } from './lineunits.js';
import { partExtent, captionOf } from './toc.js';
import { isPdfView, pdfHere, pageOfSelection, pageRef } from './pdfview.js';
import { snippetOf, addSnippets, sendSnippets, boxMenu, clipLabel } from './basket.js';
import { linesEditable, lineMenuParts, pickedItems, replaceLines } from './lineedit.js';
import { diagramStyles, diagramColors, defaultStyle, defaultColors, blockMarks, docMarks, directionOf, flipDirection, makePrompt } from './diagramstyles.js';

/**
 * 읽는 화면에서 고른 글의 서식 항목과, 형광펜이면 [메모 달기, 이 형광펜 지우기] (D142·D143 — wordpick.js. main.js 가 잇는다: 여기서 부르면 import 순환이 생긴다)
 * @type {() => ({ items: MenuItem[], edit: MenuItem[], mark: MenuItem[] | null } | null)}
 */
let wordMenu = () => null;
/** @param {() => ({ items: MenuItem[], edit: MenuItem[], mark: MenuItem[] | null } | null)} fn */
export function useWordMenu(fn) {
  wordMenu = fn;
}
import { openExternal, remoteMode } from './api.js';
import { isCode, isViewable } from './icons.js';
import { colName, columnMenu, chartRange, markRange } from './csvview.js';
import { openChart, domTable } from './quickchart.js';
import { $, toast, copyText, rangeText, lineRef, isMd, isHtml, basename, linkTargets } from './util.js';
import { t } from './i18n.js';
import { viewing } from './viewmode.js';
import { extDocItems } from './ext.js';
import { aiName, reviewPrompt, slidePrompt, sendItem } from './aitool.js';
import { printDoc, openPrint, canSavePdf, canExportHtml } from './printdoc.js';
import { copyParts, copyTable, tableSize } from './tablecopy.js';

let menuAt = [0, 0];   // 메뉴를 띄운 자리 — 이어서 고르는 메뉴(다른 근거함)를 거기에
let doc = null;   // 메뉴를 띄운 탭의 문서 {path, lines}. 문서를 그리지 못했으면 null

const sourceLines = (text) => text.replace(/^\uFEFF/, '').split(/\r\n?|\n/);

/** doc.js·htmldoc.js 가 칸(pane)에 문서를 그릴 때마다 원문을 넘긴다 (문서 없음 화면이면 path 가 null). */
export function setDocSource(pane, path, text = '') {
  pane.source = path == null ? null : { path, lines: sourceLines(text) };
}

/** 칸이 그린 원문이 text 와 같은지 — 줄바꿈 종류와 BOM 은 보지 않는다 (화면이 같다) */
export function sameSource(pane, path, text) {
  const shown = pane.source;
  if (shown?.path !== path) return false;
  const lines = sourceLines(text);
  return lines.length === shown.lines.length && lines.every((line, i) => line === shown.lines[i]);
}

// 우클릭으로 고르는 블록. 가장 안쪽 것을 고른다 (목록 항목 안의 단락이면 단락, 표의 칸이면 표)
const BLOCKS = 'img, pre.mermaid, pre.lec-chart, .diagram-error, .code-block, .math-block, table, h1, h2, h3, h4, h5, h6, li, p, dt, dd, blockquote';
const HEADING = /^H[1-6]$/;

function pickBlock(target, view) {
  // 다이어그램 글자(foreignObject 안의 <p>)나 메타데이터 표의 칸은 따로 고르지 않고 통째로 고른다
  const el = target.closest('.front-matter, pre.mermaid, pre.lec-chart') || target.closest(BLOCKS);
  return el && el !== view && view.contains(el) ? el : null;
}

// ---- 원문 줄 범위 ------------------------------------------------------------

const isBlank = (n) => !doc.lines[n - 1]?.trim();

/** [시작, 끝] (1부터, 끝 포함). 끝의 빈 줄은 뺀다. */
function lineRange(el) {
  const holder = el.hasAttribute('data-lines') ? el
    : el.querySelector(':scope > [data-lines], :scope > pre > [data-lines]') || el.closest('[data-lines]');
  const m = /^(\d+)-(\d+)$/.exec(holder?.dataset.lines || '');
  if (!m) return null;
  let end = Math.min(+m[2], doc.lines.length);
  while (end > +m[1] && isBlank(end)) end -= 1;
  return [+m[1], end];
}

/** 제목부터 다음 같은 수준 이상의 제목 앞까지. 문서 끝까지 가면 맨 뒤의 각주 정의([^1]: ...)는 뺀다. */
function sectionRange(h) {
  const head = lineRange(h);
  if (!head) return null;
  const level = +h.tagName[1];
  let end = doc.lines.length;
  let toEnd = true;
  for (let el = h.nextElementSibling; el; el = el.nextElementSibling) {
    const next = HEADING.test(el.tagName) && +el.tagName[1] <= level && lineRange(el);
    if (next) {
      end = next[0] - 1;
      toEnd = false;
      break;
    }
  }
  while (end > head[0] && (isBlank(end) || (toEnd && /^\[\^[^\]]+\]:/.test(doc.lines[end - 1])))) end -= 1;
  return [head[0], end];
}

const sourceOf = ([a, b]) => doc.lines.slice(a - 1, b).join('\n');
// Claude Code는 '@경로' 를 파일 전체로 붙인다. 줄 범위 표기(#L40-52)는 문서화되어 있지 않아 글로 적는다 (D24)
const claudeRef = (range, note = '') => `@${doc.path} ${rangeText(range)}${note}`;

// ---- 복사 --------------------------------------------------------------------

/** 메뉴 설명·알림에 쓸 짧은 표시: 한 줄이면 앞부분, 여러 줄이면 줄 수 */
function describe(text) {
  const n = text.split('\n').length;
  if (n > 1) return t('{n}줄', { n });
  return text.length <= 40 ? text : `${text.slice(0, 40)}…`;
}

async function copyPlain(text, what = describe(text)) {
  toast(await copyText(text) ? t('복사했습니다: {what}', { what }) : t('복사하지 못했습니다'));
}

/** 그림을 PNG로. 같은 출처(/doc/*, data:)만 된다 — 인터넷 그림은 브라우저가 픽셀을 읽지 못하게 막는다 */
async function imagePng(img) {
  if (!img.complete || !img.naturalWidth) await img.decode();
  const svg = /^data:image\/svg/i.test(img.currentSrc) || /\.svg$/i.test(new URL(img.currentSrc).pathname);
  const scale = svg ? 2 : 1;   // SVG는 선명하게 2배로 그린다
  const canvas = document.createElement('canvas');
  canvas.width = Math.round((img.naturalWidth || img.width) * scale);
  canvas.height = Math.round((img.naturalHeight || img.height) * scale);
  canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
  const blob = await new Promise((resolve) => { canvas.toBlob(resolve, 'image/png'); });
  if (!blob) throw new Error(t('PNG로 바꾸지 못했습니다'));
  return { blob, size: `${canvas.width / scale}×${canvas.height / scale}` };
}

async function copyImage(img) {
  try {
    const { blob, size } = await imagePng(img);
    await copyParts({ 'image/png': blob }, t('그림 {size}', { size }));
  } catch {
    toast(t('그림을 복사하지 못했습니다'), 'error');
  }
}

// ---- 메뉴 --------------------------------------------------------------------

/** 우클릭한 블록의 이름 — 메뉴의 머리말. 캡션·자료 줄·강조글·박스글·각주도 그 이름으로, 표는 캡션으로 (D248 — 0.129 까지는 모두 '단락') */
function kindOf(el) {
  const tag = el.tagName;
  if (HEADING.test(tag)) return t('제목 ({tag})', { tag });
  if (tag === 'TABLE') return `${captionOf('table', el)?.text || t('표')} · ${tableSize(el)}`;
  if (tag === 'IMG') return el.classList.contains('external') ? t('인터넷 그림') : t('그림');
  if (el.matches('pre.lec-chart')) return t('차트');
  if (el.matches('pre.mermaid')) return t('도해');
  if (el.matches('.diagram-error')) return t('그리지 못한 그림');
  if (el.matches('.code-block')) {
    const lang = el.querySelector('.code-lang')?.textContent;
    return lang ? t('코드 ({lang})', { lang }) : t('코드');
  }
  if (el.matches('.math-block')) return t('수식');
  if (el.matches('.front-matter')) return t('문서 정보');
  if (el.matches('.lec-caption')) return t('캡션');
  if (el.matches('.lec-subtitle')) return t('부제');
  if (el.matches('.lec-source')) return t('자료·주 줄');
  if (el.closest('.footnotes')) return t('각주');
  if (el.closest('blockquote.alert')) return t('강조글');
  if (el.closest('aside.lec-textbox')) return t('박스글');
  if (tag === 'LI' || (tag === 'P' && el.parentElement?.tagName === 'LI')) return t('목록 항목');   // 항목 사이에 빈 줄이 있는 목록은 항목마다 문단
  if (el.closest('blockquote')) return t('인용');
  return t('문단');
}

/** Mermaid 다이어그램(SVG)을 PNG로. 화면 바탕색을 깔아 다크 스타일의 밝은 글자도 붙여 넣은 곳에서 보이게 한다 */
async function copyDiagram(pre) {
  try {
    const svg = pre.querySelector('svg');
    const box = svg.viewBox?.baseVal;
    const w = Math.round(box?.width || svg.getBoundingClientRect().width);
    const h = Math.round(box?.height || svg.getBoundingClientRect().height);
    const clone = svg.cloneNode(true);   // Mermaid 는 width="100%" 라서 크기를 정해 준다
    clone.setAttribute('width', w);
    clone.setAttribute('height', h);
    clone.style.maxWidth = 'none';
    const img = new Image();
    img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(clone))}`;
    await img.decode();
    const canvas = document.createElement('canvas');
    canvas.width = w * 2;
    canvas.height = h * 2;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = getComputedStyle($('#lec-content')).backgroundColor;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve) => { canvas.toBlob(resolve, 'image/png'); });
    if (!blob) throw new Error('PNG');
    await copyParts({ 'image/png': blob }, `${t('다이어그램')} ${w}×${h}`);
  } catch {
    toast(t('다이어그램을 복사하지 못했습니다'), 'error');
  }
}

/** 문서 맨 앞 frontmatter(--- … ---)의 원문 줄 범위 */
function frontMatterRange() {
  if (doc.lines[0]?.trim() !== '---') return null;
  const end = doc.lines.findIndex((line, i) => i > 0 && /^(---|\.\.\.)\s*$/.test(line));
  return end > 0 ? [1, end + 1] : null;
}

const texItem = (node) => ({ label: t('LaTeX 복사'), tip: describe(node.dataset.tex), action: () => copyPlain(node.dataset.tex) });
const editorItem = (line) => ({ label: t('외부 편집기로 이 줄 열기'), tip: `${doc.path}:${line}`, pc: true, action: () => openExternal(doc.path, line) });

/** 원문 줄 범위의 AI 로 보내기·복사 (D248): {ai}로 보내기(위치 — 0.129 까지는 복사 항목 옆의 '터미널' 단추), 위치 복사 (@경로 a~b행) */
function sendCopies(range, note = '', keys = false) {
  const ref = claudeRef(range, note);
  return [sendItem(`${ref} `, { hint: keys ? 'Shift+→' : '', tip: t('{ref} — 최근에 쓴 터미널에 (Enter 는 누르지 않음)', { ref }) }), { label: t('위치 복사'), hint: keys ? 'Shift+←' : '', tip: ref, action: () => copyPlain(ref) }];
}

/** 원문 복사 (Markdown 그대로) — 더 보기에 */
const sourceCopy = (range, label = t('원문 복사')) => ({ label, tip: `Markdown ${rangeText(range)}`, action: () => copyPlain(sourceOf(range)) });

/** 원문 줄 범위의 편집 항목 (더 보기에): 편집 모드로 열기 (D54 — '여기서 편집' 은 한 줄, D248 에서 이름을 맞춤), 외부 편집기로 이 줄 열기 */
const sourceEdits = (range) => [
  { label: t('편집 모드로 열기'), hint: 'Ctrl+E', tip: t('{a}행', { a: range[0] }), action: () => emit('edit', { line: range[0] }) },
  editorItem(range[0]),
];

/** 새 메모로 보내기 (D92): 글과 어디서 왔는지 — notes.js 가 받는다 */
const noteItem = (body, path, range) => ({ label: t('새 메모로 보내기'), tip: t('이 프로젝트의 메모에 — 어디서 왔는지도 함께'), action: () => emit('new-note', { body, path, line: range?.[0] || 0, end: range?.[1] || 0 }) });

/**
 * 담기·보내기 (D63·D65): 이 문서의 줄 범위(range)를 조각으로. info: {kind, name, label, text?, plain?} — basket.js 의 snippetOf.
 * main: 담기 (메뉴에), more: 다른 근거함에 담기·문서로 보내기·새 메모로 보내기 (더 보기에 — D248)
 */
function takeParts(range, info, labels = [t('담기'), t('문서로 보내기…')], hint = '') {
  const from = doc;
  const snip = () => snippetOf(from, range, info);
  return {
    main: [{ label: clipLabel(labels[0]), hint, tip: t('지금 근거함에 — 사이드바 \'담기\' 탭에서 모아 보고 보냅니다'), action: () => addSnippets([snip()]) }],
    more: [{ label: t('다른 근거함에 담기…'), hint: hint && 'Alt+Shift+C', tip: t('근거함을 고르거나 새로 만들어 담습니다'), action: () => boxMenu(menuAt[0], menuAt[1], (to) => addSnippets([snip()], '', to)) },
      { label: labels[1], tip: t('열린 문서 탭이나 새 문서로 바로'), action: () => sendSnippets([snip()]) },
      noteItem(info.text ?? sourceOf(range), from.path, range)],
  };
}

/**
 * 하이라이트한 곳(spotlight.js 의 litAt — 장 하이라이트의 장, 고른 줄) 안에서 우클릭하면 나오는 선택 상자 (D74·D75).
 * 맨 위 'Claude로 보내기' 는 그 범위의 위치(@경로 a~b행)를 최근에 초점이 있던 터미널(D194)에 Enter 없이 넣는다 — 우클릭만으로는 보내지 않는다.
 * 그 밖에 위치·원문 복사, 담기·문서로 보내기(md 만), 그 블록(코드 화면은 그 줄)의 보통 메뉴, 하이라이트 해제. 범위는 원문 줄.
 * 보내기·복사는 키(Shift+→·Shift+←·Ctrl+C)와 같은 함수다. 하이라이트로 할 일이 늘면 이 상자에 더한다.
 * hl: litAt 의 {path, range, ref, text, code}. blockMenu: 우클릭한 블록의 보통 메뉴를 띄우는 함수 (없으면 null)
 */
function litMenu(hl, selected, blockMenu, own = []) {
  const { range, ref, text } = hl;
  const chart = hl.chapter ? null : litChart(range);
  const name = hl.chapter ? t('하이라이트한 곳') : litOneLine() ? t('현재 줄') : t('고른 줄');
  /** @type {MenuItem[]} */
  const uniques = own.filter((it) => !(chart && it !== '-' && 'label' in it && it.label === t('차트로 미리 보기')));
  if (chart) uniques.push(chart);
  if (chart && hl.code) uniques.push({ label: t('이 범위를 표로'), tip: t('맨 위 행을 머리행으로 어림합니다'), action: () => markRange($('#lec-view'), range) });
  /** @type {MenuItem[]} */
  const copies = [];
  if (selected) copies.push({ label: t('고른 글 복사'), tip: describe(selected), action: () => copyPlain(selected) });
  copies.push({ label: t('원문 복사'), hint: 'Ctrl+C', tip: `${hl.code ? '' : 'Markdown '}${rangeText(range)}`, action: copyLitSource },
    { label: t('위치 복사'), hint: 'Shift+←', tip: ref, action: copyLitRef });
  const takes = hl.code ? { main: [], more: [noteItem(text, hl.path, range)] }
    : takeParts(range, { kind: hl.chapter ? 'section' : 'block', name, label: describe(text.replace(/\s+/g, ' ').trim()) }, undefined, hl.chapter ? '' : 'Alt+C');
  /** @type {MenuItem[]} */
  const edits = !hl.chapter && linesEditable() && litOneLine() ? [{ label: t('여기서 편집'), hint: 'F2', action: () => editHere() }] : [];
  if (!hl.chapter && linesEditable()) edits.push(...pickedItems());
  /** @type {MenuItem[]} */
  const views = [];
  if (blockMenu) views.push({ label: hl.code ? t('이 줄의 메뉴…') : t('이 블록의 메뉴…'), tip: t('이 범위 밖에서 우클릭할 때의 메뉴'), action: blockMenu });   // ui.js 가 메뉴를 닫은 뒤에 연다
  views.push(releaseItem());
  /** @type {MenuItem[]} */
  const danger = !hl.chapter && linesEditable() ? [{ label: t('줄 지우기'), hint: 'Delete', tip: rangeText(range), action: () => emit('line-delete', {}) }] : [];
  return menuGroups([{ header: `${name} · ${rangeText(range)}` }], uniques,
    [{ label: t('{ai}로 보내기', { ai: aiName() }), hint: 'Shift+→', tip: t('최근에 쓴 터미널에 (Enter 는 누르지 않음) — 숫자 키를 누른 채 누르거나 Shift+숫자는 그 번호의 터미널에'), send: true, action: sendLit },
      ...(!hl.code && isMd(hl.path) ? [reviewItem(ref, t('이 범위 다듬기 점검 요청'))] : [])], copies, takes.main, edits, views, moreItems(takes.more), danger);
}

/** 표를 차트로 — 캡션은 제목과 단위를 어림하는 데 쓴다 (D86). range: 이 원문 줄의 행만 */
function chartTable(table, range = null) {
  const caption = captionOf('table', table)?.text || '';
  openChart({ ...domTable(table, range), title: caption || t('표'), caption });
}

/** 하이라이트한 곳이 표 하나의 행이면 차트 항목 (그 행만). 데이터 보기는 그 행들을 — 그 화면의 이름 '차트로 보기' 그대로,
 * Lectern 문서는 그 표의 행들을 — 문서는 그대로라 '차트로 미리 보기' (D248) */
function litChart(range) {
  const view = $('#lec-view');
  if (view.csv && view.classList.contains('csv-view')) return { label: t('차트로 보기'), tip: t('고른 행'), action: () => chartRange(view, range) };
  if (view.classList.contains('code-view')) return null;
  const hit = [...view.querySelectorAll('table')].filter((table) => domTable(table, range).rows.length);
  if (hit.length !== 1) return null;
  return { label: t('차트로 미리 보기'), tip: t('고른 행'), action: () => chartTable(hit[0], range) };
}

/** 블록을 담을 범위와 이름: 표·그림·차트 등은 캡션과 바로 뒤의 '자료:' 줄까지 (toc.js 의 partExtent) */
function blockTake(picked) {
  // 강조글·인용 안의 단락·목록이면 박스 통째로 ('> [!WARNING]' 머리줄까지 — 안의 단락만 담으면 박스의 종류를 잃는다)
  let el = picked;
  for (let box = picked.closest('blockquote'); box; box = box.parentElement?.closest('blockquote')) el = box;
  const ext = partExtent(el);
  const spans = ext.els.map(lineRange).filter(Boolean);
  if (!spans.length) return null;
  const range = [Math.min(...spans.map((s) => s[0])), Math.max(...spans.map((s) => s[1]))];
  // 이름: 캡션, 없으면 목차의 이름표(차트 'Vega-Lite · 제목', 표 '머리행 · 3행 2열' 등), 그 밖의 블록은 그 글
  const label = ext.caption || ext.label || describe(el.innerText.replace(/\s+/g, ' ').trim());
  return { range, info: { kind: ext.kind || 'block', name: ext.kind === 'chart' ? t('차트') : kindOf(el), label } };
}

/**
 * Alt+C (D197): 지금 근거함에 담는다 — 고른 글, 고른 줄, 아니면 현재 줄의 블록(표·그림은 캡션과 '자료:' 줄까지, 제목은 그 절 전체 — 우클릭 '담기'와 같게).
 * md 문서에서만. 무엇을 담았는지는 알림에
 */
function hereSnippet() {
  if (isPdfView()) return pdfHere();   // PDF (D201) — 고른 글, 담은 곳은 그 쪽
  const view = $('#lec-view');
  const at = (where, snip) => ({ snip, rect: where.getBoundingClientRect() });
  const cur = S.pane?.current;
  if (cur?.type !== 'doc' || !isMd(cur.path) || S.pane.editor || S.pane.source?.path !== cur.path) {
    toast(t('Lectern 문서를 읽는 화면에서 담습니다 — 고른 글, 고른 줄, 현재 줄의 블록'));
    return null;
  }
  doc = S.pane.source;
  const sel = getSelection();
  const selected = !sel.isCollapsed && view.contains(sel.anchorNode) ? sel.toString().trim() : '';
  const picked = selected && selectionRange(sel);
  if (picked) {
    return at(sel.getRangeAt(0), snippetOf(doc, picked, { kind: 'text', name: t('고른 글'), label: describe(selected.replace(/\s+/g, ' ')), text: selected, plain: true }));
  }
  const span = /** @type {[number, number] | null} */ (litSpan());
  if (span) {
    return at(blockOfLine(view, span[1]) || view, snippetOf(doc, span, { kind: 'block', name: t('고른 줄'), label: describe(sourceOf(span).replace(/\s+/g, ' ').trim()) }));
  }
  const line = hereLine();
  let block = line ? blockOfLine(view, line) : null;
  if (block?.matches('ul, ol, dl')) block = block.querySelector(`[data-lines="${block.dataset.lines}"]`) || block;   // 항목이 하나뿐인 목록 — 줄 범위가 같은 그 항목
  let el = block && pickBlock(block, view);
  const ex = el?.closest('.lec-exhibit');   // 캡션·자료 줄에 있으면 그 표·그림을
  if (ex) el = /** @type {HTMLElement} */ (ex.querySelector('table, img, pre.mermaid, pre.lec-chart, .diagram-error') || el);
  if (!el || el.matches('.front-matter')) {
    toast(t('담을 줄이 없습니다 — ↑·↓ 로 현재 줄을 옮기거나 글을 고르세요'));
    return null;
  }
  if (HEADING.test(el.tagName)) {
    const section = sectionRange(el);
    const name = el.textContent.trim();
    return section ? at(el, snippetOf(doc, section, { kind: 'section', name: t("'{name}' 절", { name: describe(name) }), label: name })) : null;
  }
  const take = blockTake(el);
  return take ? at(el, snippetOf(doc, take.range, take.info)) : null;
}

/** Alt+C: 지금 근거함에 담는다 (D197) */
export function clipHere() {
  const here = hereSnippet();
  if (here) addSnippets([here.snip]);
}

/** Alt+Shift+C: 근거함을 골라 담는다 (D199) — 고르는 창은 담을 것의 바로 아래에 */
export function clipHereTo() {
  const here = hereSnippet();
  if (here) boxMenu(here.rect.left, here.rect.bottom + 6, (to) => addSnippets([here.snip], '', to));
}

/** 앱 안에서 여는 링크의 대상 — 새 창에서 열기 (D95). 앱 밖의 앱으로 여는 경로 표기면 null */
function linkTarget(link) {
  if (linkTargets.has(link)) return linkTargets.get(link);
  const { path, line } = link.dataset;
  if (!path || !link.matches('.path-link')) return null;
  if ((isMd(path) || isHtml(path)) && S.fileMap.has(path)) return { type: 'doc', path };
  return isViewable(basename(path)) ? { type: 'code', path, line: line ? Number(line) : undefined } : null;
}

/**
 * 도해 스타일·색 조합·방향 (D212·D213) — 그림·차트 블록 안의 표시 줄('%% 스타일: 3 · 색: 2', 차트는 '// 색: 2')을 고른 번호로 쓰고 바꾸고 지운다.
 * 방향은 그 블록의 방향 글자(flowchart LR↔TD, rankdir)만. 계산은 diagramstyles.js (setMark·flipDirection), 저장은 한 줄 편집과 같은 길 (Ctrl+Z).
 * 바꾸는 단위는 그 블록 전체다 — 같은 표시 줄이 다른 그림에도 있으므로, 줄 하나로 자리를 찾으면 원문이 그사이 바뀌었을 때
 * 다른 그림의 줄을 고칠 수 있다. 블록이 그대로일 때만 쓴다
 */
function diagramItems(el) {
  const chart = el.dataset.chart;
  const kind = el.matches('pre.mermaid') ? 'mermaid' : chart === 'dot' ? 'dot' : chart ? 'chart' : '';
  const range = kind && doc && linesEditable() ? lineRange(el) : null;
  if (!range) return { main: [], more: [] };
  const [a, b] = range;   // 여는 줄(```mermaid) ~ 닫는 줄
  const block = doc.lines.slice(a - 1, b);
  const closed = b > a && /^\s*(\x60{3,}|~{3,})\s*$/.test(block.at(-1) || '');   // 닫는 펜스 (\x60 은 백틱 — 글자로 적으면 시험의 원문 읽개가 템플릿으로 본다)
  const body = block.slice(1, closed ? -1 : undefined);
  const src = body.join('\n');
  const own = blockMarks(src, kind);
  const fromDoc = docMarks(doc.lines.join('\n'));
  const { path } = doc;
  const pane = S.pane;
  const save = async (next, done) => {
    try {
      const r = await replaceLines(pane, path, a, block, [block[0], ...next, ...(closed ? [block.at(-1)] : [])]);
      if (r) toast(done);
      else toast(t('다른 곳에서 이 그림이 바뀌어 저장하지 않았습니다 — 다시 우클릭해 고르세요'), 'error');
    } catch (e) {
      toast(t('저장하지 못했습니다: {error}', { error: e.message }), 'error');
    }
  };
  /** 지금 그린 번호 — key: 'style' | 'colors' */
  const nowOf = (key) => Number(key === 'style' ? el.dataset.diagramStyle : el.dataset.diagramColors) || own[key] || fromDoc[key] || (key === 'style' ? defaultStyle() : defaultColors());
  /** '3 카드' — 메뉴의 오른쪽 글 (번호만으로는 무엇인지 모른다 — D214) */
  const named = (key) => {
    const n = nowOf(key);
    const s = (key === 'style' ? diagramStyles() : diagramColors()).find((x) => x.n === n);
    return s ? `${n} ${s.name}` : '';
  };
  /** 고르기 창 (D214 — diagrampick.js): 그 그림을 번호마다 그려 보인다. 쓰는 것은 여기의 save — 블록이 그대로일 때만 */
  const picker = (key) => emit('diagram-pick', { key, kind, chart, body, now: nowOf(key), own: own[key] || 0,
    base: fromDoc[key] || (key === 'style' ? defaultStyle() : defaultColors()), fromDoc, save, tab: pane?.tab || S.tab, path, lines: [a, b], ai: aiName() });
  /** @type {MenuItem[]} */
  const items = [];
  /** @type {MenuItem[]} */
  const more = [];
  if (kind !== 'chart') items.push({ label: t('도해 스타일…'), hint: named('style'), tip: t('이 그림을 번호마다 그려 보이는 창을 엽니다 — 고르면 그림 블록에 표시 줄 하나를 씁니다'), action: () => picker('style') });
  items.push({ label: t('색 조합…'), hint: named('colors'), tip: t('차트의 계열 색, 도해의 상자·강조 색 — 이 그림을 번호마다 그려 보입니다'), action: () => picker('colors') });
  // 내 도해 스타일·내 색 조합 만들기 (D215) — 그 그림의 자리를 담은 요청 글을 터미널에 (Enter 없이 — D51). 만든 파일은 고르기 창에 나온다. 드물어 더 보기에 (D248)
  more.push({ label: kind === 'chart' ? t('이 색으로 내 색 조합 만들기…') : t('이 모양으로 내 도해 스타일 만들기…'),
    tip: t('{ai} 에게 이 그림으로 내 것을 만들어 달라는 요청 — 터미널에 (Enter 는 누르지 않음)', { ai: aiName() }),
    action: () => emit('term-paste', makePrompt(kind === 'chart' ? 'colors' : 'style', lineRef(path, [a, b]))) });
  const dir = directionOf(body, kind === 'chart' ? '' : kind);
  if (dir) {
    items.push({ label: dir.dir === 'LR' ? t('세로로 바꾸기') : t('가로로 바꾸기'), tip: t('그림의 방향 글자만 바꿉니다 (flowchart LR ↔ TD, rankdir) — 상자가 많아 글자가 작으면 세로로'),
      action: () => {
        const next = flipDirection(body, kind);
        if (next) save(next, dir.dir === 'LR' ? t('세로로 바꿨습니다 — Ctrl+Z 로 되돌립니다') : t('가로로 바꿨습니다 — Ctrl+Z 로 되돌립니다'));
      } });
  }
  return { main: items, more };
}

/**
 * 블록에서만 하는 일: 표 복사·그림 복사·코드 복사·링크 등 (하이라이트 메뉴에서도 바로 보인다). {main, more} — more 는 더 보기에 (D248).
 * deck: 슬라이드의 장 안 — 장의 항목이 맨 위에 오므로 '차트로 미리 보기' 도 더 보기에
 */
function uniqueItems(el, target, deck = false) {
  /** @type {MenuItem[]} */
  const items = [];
  /** @type {MenuItem[]} */
  const more = [];
  const tag = el.tagName;
  // 블록 안에서 누른 작은 것: 문장 속 수식, 링크
  const math = target.closest('[data-tex]');
  if (math && math !== el && el.contains(math)) items.push(texItem(math));
  const link = target.closest('a[data-lec-href]');
  if (link) {
    if (link.dataset.lecOpen != null || link.matches('.path-link')) {   // 앱 안에서 여는 링크 (D91 — Ctrl+누르기와 같다)
      items.push({ label: t('새 문서 탭에서 열기'), hint: t('Ctrl+누르기'), action: () => link.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ctrlKey: true })) });
    }
    const target = linkTarget(link);
    if (target) items.push({ label: t('새 창에서 열기'), action: () => emit('open-window', target) });
    items.push({ label: t('링크 주소 복사'), tip: link.dataset.lecHref, action: () => copyPlain(link.dataset.lecHref) });
  }
  if (tag === 'IMG') {
    if (el.classList.contains('external')) items.push({ label: t('그림 주소 복사'), tip: el.src, action: () => copyPlain(el.src) });
    else items.push({ label: t('그림 복사'), tip: t('PNG — 워드·PPT·메일에 붙여 넣기'), action: () => copyImage(el) });
  } else if (tag === 'TABLE') {
    items.push({ label: t('표 복사'), tip: t('엑셀에 붙이면 칸이 나뉘고, 워드·메일에는 표로'), action: () => copyTable(el) });
    (deck ? more : items).push({ label: t('차트로 미리 보기'), tip: t('문서는 그대로 — 시간·단위를 어림해 선·막대로 그려 봅니다'), action: () => chartTable(el) });
  } else if (el.matches('.code-block')) {
    const code = el.querySelector('pre').textContent.replace(/\n$/, '');
    items.push({ label: t('코드 복사'), action: () => copyPlain(code) });
  } else if (el.matches('pre.mermaid, pre.lec-chart')) {
    if (el.querySelector('svg')) items.push({ label: t('그림 복사'), tip: t('PNG — 워드·PPT·메일에 붙여 넣기'), action: () => copyDiagram(el) });
    const d = diagramItems(el);   // 도해 스타일·색 조합·방향 (D212·D213)
    items.push(...d.main);
    more.push(...d.more);
  } else if (el.matches('.math-block')) {
    items.push(texItem(el));
  }
  if (!HEADING.test(tag)) items.push(...extDocItems(lineRange(el)));   // 꽂힌 것의 항목 (ext.js — Lectern 판은 없다)
  return { main: items, more };
}

/**
 * 블록의 보통 메뉴 (D248 의 차례 — ui.js 의 menuGroups): 블록만의 일 → 고치기 → AI 로 보내기·복사 → 담기 → 보기 → 더 보기 ▸ → 지우기.
 * parts: lineedit.js 의 고치는 항목 (lineMenuParts), views: 하이라이트 항목 (spotlight.js), deck: 슬라이드의 장 안 (제목은 절이 아니라 장의 제목)
 */
function blockItems(el, target, views, parts, deck) {
  const tag = el.tagName;
  const uniq = uniqueItems(el, target, deck);
  const plain = !el.matches('img, table, .code-block, pre.mermaid, pre.lec-chart, .math-block, .diagram-error, .front-matter');
  const text = plain ? el.innerText.trim() : '';
  /** @type {MenuItem[]} */
  let sends = [];
  /** @type {MenuItem[]} */
  const copies = [];
  /** @type {MenuItem[]} */
  let edits = [];
  /** @type {MenuItem[]} */
  const folds = [];
  /** @type {MenuItem[]} */
  const moreFolds = [];
  let take = { main: /** @type {MenuItem[]} */ ([]), more: /** @type {MenuItem[]} */ ([]) };
  if (HEADING.test(tag) && !deck) {
    const section = sectionRange(el);
    if (section) {
      const name = el.textContent.trim();
      sends = sendCopies(section, ` (${t("'{name}' 절", { name })})`);
      copies.push(sourceCopy(section, t('이 절 원문 복사')));
      edits = sourceEdits(section);
      take = takeParts(section, { kind: 'section', name: t("'{name}' 절", { name: describe(name) }), label: name }, [t('이 절 담기'), t('이 절을 문서로 보내기…')]);
    }
    if (el.id) {
      const anchor = `${doc.path}#${el.id}`;
      copies.push({ label: t('절 링크 복사'), tip: anchor, action: () => copyPlain(anchor) });
    }
    if (el.classList.contains('lec-fold') || el.parentElement === $('#lec-view')) {
      const level = +tag[1];
      folds.push({ label: t('같은 수준({tag}) 모두 접기', { tag }), action: () => foldLevel(level, true) });
      moreFolds.push({ label: t('같은 수준({tag}) 모두 펴기', { tag }), action: () => foldLevel(level, false) });
    }
  } else {
    const range = el.matches('.front-matter') ? frontMatterRange() : lineRange(el);
    if (range) {
      sends = sendCopies(range, '', !deck && plain);   // 우클릭한 블록이 현재 줄이 된다 (spotlight.js 의 rightDown) — 키가 같은 일을 한다
      copies.push(sourceCopy(range));
      edits = sourceEdits(range);
    }
    const tk = range && !el.matches('.front-matter') && blockTake(el);   // 맨 앞 설정은 담지 않는다
    if (tk) take = takeParts(tk.range, tk.info);
  }
  if (text) sends.push({ label: t('글 복사'), action: () => copyPlain(text) });
  // 슬라이드는 장의 항목이 맨 위에 오므로 담기·하이라이트도 더 보기에 (열두 줄 안쪽 — D248)
  const cells = parts.cell.length ? [{ label: t('칸'), sub: parts.cell, action: () => {} }] : [];
  const quiet = deck || tag === 'TABLE';   // 표는 행·열 항목이 많아 하이라이트를 더 보기에 (D248)
  return menuGroups([{ header: kindOf(el) }], uniq.main, [...parts.edit, ...cells], sends, deck ? [] : take.main, [...folds, ...(quiet ? [] : views)],
    moreItems(copies, uniq.more, deck ? [...take.main, ...take.more] : take.more, moreFolds, parts.more, edits, quiet ? views : []), parts.danger);
}

/** 고른 글이 든 블록들의 원문 줄 범위 (고른 글 담기의 담은 곳) */
function selectionRange(sel) {
  const els = [sel.anchorNode, sel.focusNode].map((n) => (n?.nodeType === 1 ? n : n?.parentElement)?.closest('[data-lines]')).filter(Boolean);
  const spans = (els.some((el) => !isSubtitle(el)) ? els.filter((el) => !isSubtitle(el)) : els)   // 부제(D266)의 줄은 맨 앞 설정에 있다
    .map(lineRange).filter(Boolean);
  return spans.length ? [Math.min(...spans.map((s) => s[0])), Math.max(...spans.map((s) => s[1]))] : null;
}

/** md 문서 스타일을 쓸 수 있는 화면인지 (D103) — mdstyle.js 를 import 하면 순환이 생긴다 */
function canStyle() {
  const view = S.pane?.view;
  // html 문서를 보여도 dataset.docPath 에는 앞의 md 문서가 남아 있다 — 메뉴의 문서와 같을 때만
  return !!view?.dataset.docPath && view.dataset.docPath === doc?.path && isMd(view.dataset.docPath) && !view.classList.contains('lec-marp') && linesEditable();
}

/** 이 범위의 다듬기 점검 요청 (D148) — ref: '@경로' 또는 '@경로 a~b행'. 터미널에 Enter 없이 (D51) */
const reviewItem = (ref, label = t('다듬기 점검 요청')) => ({ label, tip: t('{ai} 에게 틀린 말과 읽기 어려운 곳을 표로 먼저 찾아 달라는 요청 — 터미널에 (Enter 는 누르지 않음)', { ai: aiName() }),
  action: () => emit('term-paste', reviewPrompt(ref)) });

/** 문서 빈 곳의 메뉴 (D248): AI 로 보내기·위치 복사 → 편집 모드 → 접기·하이라이트 → 내보내기 ▸ → 더 보기 ▸ (경로·편집기·탐색기·문서 스타일). 다듬기 점검·내 문체는 탭 막대 'AI 요청' 에 */
function docItems(views = []) {
  const pp = pathParts(doc.path, true);
  /** @type {MenuItem[]} */
  const folds = hasFolds() ? [{ label: t('모두 접기'), action: () => foldAll(true) }, { label: t('모두 펴기'), action: () => foldAll(false) }] : [];
  return menuGroups([{ header: doc.path }], pp.send, [{ label: t('편집 모드로 열기'), hint: 'Ctrl+E', action: () => emit('edit') }],
    [...folds, ...views], [{ label: t('내보내기'), sub: printItems, action: () => {} }],
    moreItems(pp.copy, [...pp.open, ...pp.reveal], canStyle() ? [{ label: t('Lectern 문서 스타일…'), tip: t('문서 방식과 머리글 모양을 고릅니다'), action: () => emit('md-style') }] : []));
}

/** 'PDF로 저장…'(창 모드의 md 문서 — 보고서 양식, 브라우저 머리글 없이)과 '인쇄…'. 그 밖(html 문서·브라우저 개발 모드)은 인쇄 창 하나 (D131) */
function printItems() {
  // 'html로 저장…' (D144): 내보내기 창을 html 형식으로 — 보통 md 문서만 (슬라이드는 'html 로 전환'), 브라우저 개발 모드에서도
  // 'Word로 저장…' (D146): 같은 창을 Word 형식으로 — 고쳐 쓸 docx, 회사 Word 양식을 빌린다
  const html = canExportHtml(doc?.path) ? [{ label: t('html로 저장…'), tip: t('지금 화면 스타일 그대로 html 파일 하나로 — 그림·차트·수식이 파일 안에 들어갑니다'), action: () => openPrint('html') },
    { label: t('Word로 저장…'), tip: t('Word 에서 고쳐 쓸 docx 로 — 회사 Word 양식을 고를 수 있습니다'), action: () => openPrint('docx') }] : [];
  if (!canSavePdf(doc?.path)) {
    const tip = remoteMode() ? t("이 브라우저의 인쇄 창에서 대상을 'PDF로 저장'으로 고르면 이 기기에 PDF 로 저장합니다 (원격 모드)")   // D229 — 집 PC 가 아니라 이 기기
      : t("프린터에서 'Microsoft Print to PDF'를 고르면 PDF로 저장");
    return [{ label: t('인쇄 / PDF로 저장…'), tip, action: printDoc }, ...html];
  }
  // 둘 다 내보내기 창을 연다 (D134 — 옵션과 미리보기). 처음 누를 단추만 다르다
  if (S.pane.view.classList.contains('lec-deck')) {   // Lectern 슬라이드: 한 장이 한 쪽 (base.css 의 @page lec-slide)
    return [{ label: t('PDF로 저장…'), tip: t('미리 보고 저장합니다 — 슬라이드 한 장이 한 쪽, 브라우저가 붙이는 날짜·주소는 없습니다'), action: () => openPrint('pdf') },
      { label: t('인쇄…'), tip: t('미리 보고 인쇄합니다 — 슬라이드 한 장이 한 쪽'), action: () => openPrint('print') }];
  }
  return [{ label: t('PDF로 저장…'), tip: t('글꼴·여백·쪽 머리를 고르고 미리 본 뒤 A4 PDF 로 저장합니다 — 브라우저가 붙이는 날짜·주소는 없습니다'), action: () => openPrint('pdf') },
    { label: t('인쇄…'), tip: t('글꼴·여백·쪽 머리를 고르고 미리 본 그대로 인쇄합니다 — 프린터·매수는 인쇄 창에서'), action: () => openPrint('print') }, ...html];
}

/** 코드 화면의 줄 번호 (요소·글 위치가 든 줄) */
const lineOf = (node) => Number((node?.nodeType === 1 ? node : node?.parentElement)?.closest?.('.cv-line')?.dataset.line) || 0;

/** 코드 화면의 우클릭 메뉴 — 하이라이트한 곳 안이면 그 범위의 선택 상자 (D75), '이 줄의 메뉴…' 로 아래의 줄 메뉴 */
function codeMenu(e, view, x, y) {
  const path = view.dataset.codePath;
  if (!path || e.target.closest?.('#lec-findbar')) return;
  e.preventDefault();
  const head = view.csv && e.target.closest?.('.csv-head th[data-col]');
  if (head) {   // 열 머리: 계산 열·차트 (D86)
    showMenu(x, y, columnMenu(view, Number(head.dataset.col)));
    return;
  }
  const sel = getSelection();
  const selected = !sel.isCollapsed && view.contains(sel.anchorNode) ? sel.toString() : '';
  const hl = litAt(e.clientY);
  if (hl) {
    showMenu(x, y, litMenu(hl, selected.trim(), () => codeLineMenu(e, view, x, y)));
    return;
  }
  codeLineMenu(e, view, x, y);
}

function codeLineMenu(e, view, x, y) {
  const path = view.dataset.codePath;
  const row = e.target.closest?.('.cv-line');
  const line = Number(row?.dataset.line) || 0;
  const end = Number(row?.dataset.end) || line;   // csv 의 한 행이 여러 줄이면 (따옴표 안 줄바꿈 — csvview.js)
  // csv 표의 행은 칸을 이은 글이 아니라 원문 줄로
  const rowText = row?.tagName === 'TR' ? (view.codeText || '').split('\n').slice(line - 1, end).join('\n') : row?.textContent;
  const sel = getSelection();
  const selected = !sel.isCollapsed && view.contains(sel.anchorNode) ? sel.toString() : '';
  let range = line ? [line, end] : null;
  if (selected) {
    const a = lineOf(sel.anchorNode);
    const b = lineOf(sel.focusNode);
    if (a && b) range = [Math.min(a, b), Math.max(a, b)];
  }
  const sheet = view.dataset.sheet || '';   // 엑셀 보기 (D77) — 행은 엑셀의 행 번호, 보기만
  /** @type {MenuItem[]} */
  const copies = [];
  if (selected) copies.push({ label: t('고른 글 복사'), tip: describe(selected.trim()), action: () => copyPlain(selected) });
  const cell = sheet && !selected ? e.target.closest?.('td:not(.csv-rn):not(.csv-calc)') : null;
  if (cell && row) {   // 엑셀의 칸: 그 칸의 글 (이름은 B3 처럼 — 고른 표면 그 표의 왼쪽 끝부터, D86)
    const name = `${colName(Number(view.dataset.firstCol || 0) + (view.csv?.region?.c0 ?? 0) + cell.cellIndex - 1)}${line}`;
    copies.push({ label: t('이 칸 복사'), tip: `${name} · ${describe(cell.textContent)}`, action: () => copyPlain(cell.textContent) });
  }
  if (row && !selected) copies.push({ label: sheet ? t('이 행 복사') : t('이 줄 복사'), tip: describe(rowText), action: () => copyPlain(rowText) });
  copies.push({ label: isCode(path) ? t('코드 전체 복사') : t('전체 복사'), action: () => copyPlain(view.codeText || '', t('{name} 전체', { name: path })) });
  /** @type {MenuItem[]} */
  const edits = [];
  const pp = pathParts(path, true);
  /** @type {MenuItem[]} */
  let sends = pp.send;   // 줄이 없으면 파일의 위치
  if (range) {
    const ref = lineRef(path, range, sheet);
    sends = [sendItem(`${ref} `, { tip: t('{ref} — 최근에 쓴 터미널에 (Enter 는 누르지 않음)', { ref }) }), { label: t('위치 복사'), tip: ref, action: () => copyPlain(ref) }];
    if (!sheet) {
      edits.push({ label: t('편집 모드로 열기'), hint: 'Ctrl+E', tip: t('{a}행', { a: range[0] }), action: () => emit('edit', { line: range[0] }) },
        { label: t('외부 편집기로 이 줄 열기'), tip: t('{a}행', { a: range[0] }), pc: true, action: () => openExternal(path, range[0]) });
    }
  }
  const header = { header: range ? `${path} ${sheet ? `${t("'{name}' 시트", { name: sheet })} ` : ''}${rangeText(range)}` : path };
  row?.classList.add('lec-picked');
  showMenu(x, y, menuGroups([header], edits, sends, copies, spotlightItems(e.target), moreItems(pp.copy, [...pp.open, ...pp.reveal])),
    () => row?.classList.remove('lec-picked'));
}

/** view: 블록을 고를 범위 (#lec-view, html 문서면 iframe 의 body). x·y: 메뉴를 띄울 화면 좌표 */
/** PDF 화면의 우클릭 메뉴 (D201 — pdfview.js): 고른 글 복사·담기, 그 쪽의 위치 복사, 기본 앱으로 열기, 경로 항목 */
function pdfMenu(e, x, y, pane = S.pane) {
  const st = pane?.pdf;
  if (!st) return;
  e.preventDefault();
  const sel = getSelection();
  const selected = !sel.isCollapsed && pane.view.contains(sel.anchorNode) ? sel.toString().trim() : '';
  const n = (selected && pageOfSelection(pane)) || Number(/** @type {Element} */ (e.target).closest?.('.pdf-pg')?.dataset.n) || st.cur;
  const ref = pageRef(st, n);
  /** @type {MenuItem[]} */
  const takes = [];
  if (selected) {
    const here = () => pdfHere(pane);
    takes.push({ label: clipLabel(t('고른 글 담기')), hint: 'Alt+C', action: () => { const h = here(); if (h) addSnippets([h.snip]); } },
      { label: t('다른 근거함에 담기…'), hint: 'Alt+Shift+C', action: () => { const h = here(); if (h) boxMenu(x, y, (to) => addSnippets([h.snip], '', to)); } });
  }
  const pp = pathParts(st.path, true);
  showMenu(x, y, menuGroups([{ header: `${basename(st.path)} · ${t('{n}쪽', { n })}` }],
    selected ? [{ label: t('고른 글 복사'), hint: 'Ctrl+C', action: () => copyText(selected).then((ok) => toast(ok ? t('복사했습니다: {what}', { what: t('고른 글') }) : t('복사하지 못했습니다'))) }] : [],
    [sendItem(`${ref} `, { hint: 'Shift+→', tip: t('{ref} — 최근에 쓴 터미널에 (Enter 는 누르지 않음)', { ref }) }),
      { label: t('위치 복사'), hint: 'Shift+←', tip: ref, action: () => copyText(ref).then((ok) => toast(ok ? t('복사했습니다: {what}', { what: ref }) : t('복사하지 못했습니다'))) }],
    takes,
    [{ label: t('기본 앱으로 열기'), tip: t('인쇄·주석·양식은 그 앱에서'), action: () => openExternal(st.path) }],
    moreItems(pp.copy, pp.reveal, [renameItem(st.path)])));
}

function openMenu(e, view, x, y) {
  menuAt = [x, y];
  if (lightOn() && !litAt(e.clientY, e.target)) {   // 흐린 곳은 끄기만 (D118) — 하이라이트한 줄 안은 고른 줄의 선택 상자 (D139)
    e.preventDefault();
    showMenu(x, y, [releaseItem()]);
    return;
  }
  if (view.classList?.contains('code-view')) {
    codeMenu(e, view, x, y);
    return;
  }
  if (view.classList?.contains('pdf-view')) {   // PDF (D201)
    pdfMenu(e, x, y);
    return;
  }
  doc = S.pane?.source ?? null;   // 보이는 칸은 선택된 탭의 칸뿐이다 (panes.js)
  if (!doc || S.view?.type !== 'doc' || S.view.path !== doc.path) return;   // 문서 화면에서만
  if (e.target.closest?.('#lec-findbar')) return;
  e.preventDefault();
  const el = pickBlock(e.target, view);
  const sel = view.ownerDocument.getSelection();
  const selected = !sel.isCollapsed && view.contains(sel.anchorNode) ? sel.toString().trim() : '';
  // 한 줄 안의 글을 골랐으면 그 글의 서식 (D142 — wordpick.js) 과 고른 글의 담기·보내기, 형광펜이면 메모 달기·지우기 (D143).
  // '이 블록의 메뉴…' 로 보통 메뉴
  const words = view === $('#lec-view') ? wordMenu() : null;
  if (words) {
    const range = selectionRange(sel);
    const one = selected.replace(/\s+/g, ' ');
    // 고른 글의 메모는 그 글로 다시 찾는다 — 줄이 밀려도 (notes.js 의 relocate)
    const memo = range ? { ...noteItem(selected, doc.path, range), action: () => emit('new-note', { body: selected, path: doc.path, line: range[0], end: range[1], find: one }) } : null;
    const takes = range ? takeParts(range, { kind: 'text', name: t('고른 글'), label: describe(one), text: selected, plain: true }, [t('고른 글 담기'), t('고른 글을 문서로 보내기…')], 'Alt+C') : { main: [], more: [] };
    // D248: 복사 → 서식(칸 줄) → 고치기 → 담기 → 더 보기 → 이 블록의 메뉴. 형광펜 안이면 메모 달기·지우기를 담기 옆에
    showMenu(x, y, menuGroups([{ header: `${t('고른 글')} · ${describe(selected)}` }], [{ label: t('고른 글 복사'), hint: 'Ctrl+C', action: () => copyPlain(selected) }], words.items, words.edit,
      [...takes.main, ...(words.mark ?? [])],
      moreItems([...takes.more.slice(0, 2), ...(words.mark || !memo ? [] : [memo])]),
      [{ label: t('이 블록의 메뉴…'), action: () => blockMenu(e, view, el, selected, x, y) }]));
    return;
  }
  // 하이라이트한 곳 안이면 그 범위의 선택 상자 (D74). '이 블록의 메뉴…' 로 아래의 보통 메뉴
  const hl = view === $('#lec-view') ? litAt(e.clientY, e.target) : null;
  const lit = hl && litMenu(hl, selected, () => blockMenu(e, view, el, selected, x, y), el ? uniqueItems(el, e.target).main : []);
  if (lit) {
    const add = newSlideItems(e.target);   // 슬라이드의 장 하이라이트 중이어도 새 장이 맨 위에 (D248)
    showMenu(x, y, add.length ? [lit[0], ...add, '-', ...lit.slice(1)] : lit);
    return;
  }
  blockMenu(e, view, el, selected, x, y);
}

const LAYOUT_NAMES = () => [['two', t('두 칸')], ['two-left', t('두 칸 — 왼쪽 넓게')], ['two-right', t('두 칸 — 오른쪽 넓게')], ['three', t('세 칸')], ['quad', t('네 칸')],
  ['left-stack', t('왼쪽 큰 칸 + 오른쪽 둘')], ['right-stack', t('오른쪽 큰 칸 + 왼쪽 둘')], ['kpi', t('숫자 넷 + 넓은 칸')], ['kpi-two', t('숫자 셋 + 두 칸')], ['stack', t('위아래')]];

/** 슬라이드의 장들 — 보이는 칸(#lec-view)의 .lec-slide-wrap 차례 */
const slideWraps = (view) => [...view.querySelectorAll('.lec-slide-wrap')];

/** 장의 이름 — 머리말 'N장 · 제목' (제목이 없으면 'N장') */
function slideName(wrap, index) {
  const title = wrap.querySelector('section.lec-slide :is(h1, h2, h3)')?.textContent.trim();
  return title ? t('{n}장 · {title}', { n: index + 1, title: describe(title) }) : t('{n}장', { n: index + 1 });
}

/** 장 위의 새 장 둘 (D248 — 장 메뉴·하이라이트 메뉴). 슬라이드가 아니거나 고칠 수 없으면 빈 배열 */
function newSlideItems(target) {
  const wrap = target?.closest?.('.lec-slide-wrap');
  if (!wrap || !linesEditable()) return [];
  const index = slideWraps(wrap.parentElement).indexOf(wrap);
  return [
    { label: t('새 장…'), hint: 'Ctrl+M', tip: t('템플릿을 골라 이 장 뒤에'), action: () => emit('slide-op', { op: 'add', index }) },
    { label: t('앞에 새 장…'), hint: 'Ctrl+Shift+M', tip: t('템플릿을 골라 이 장 앞에 — 맨 앞에도'), action: () => emit('slide-op', { op: 'add-before', index }) },
  ];
}

/**
 * 슬라이드의 장 다루기 (D96·D248 — 계산은 slideops.js, 저장은 lineedit.js 의 'slide-op'): 새 장 둘과 '이 장 ▸'·'{ai} 에게 이 장을 ▸'.
 * note: 발표자 노트 쓰기 (lineedit.js 의 lineMenuParts). 슬라이드가 아니거나 고칠 수 없으면 빈 배열
 */
function slideItems(target, x, y, note = []) {
  const wrap = target?.closest?.('.lec-slide-wrap');
  if (!wrap || !linesEditable()) return [];
  const index = slideWraps(wrap.parentElement).indexOf(wrap);
  const run = (op, dir = 0) => () => emit('slide-op', { op, index, dir });
  const ai = slideAiItems(wrap);
  return [
    { header: slideName(wrap, index) },
    ...newSlideItems(wrap),
    { label: t('이 장'), action: () => {}, sub: () => menuGroups([
      { label: t('배치 넣기…'), tip: t('칸의 뼈대를 씁니다 — 있는 칸은 이름만 바꿉니다'), action: () => showMenu(x, y, [{ header: t('이 장의 배치') }, ...LAYOUT_NAMES().map(([layout, label]) => ({ label, action: () => emit('slide-op', { op: 'layout', index, layout }) }))]) },
      { label: t('템플릿 바꾸기…'), tip: t('이 장의 글은 새 칸으로 옮겨 담습니다'), action: run('template') },
      { label: t('장 모양…'), tip: t('보통 · 장 구분 · 어두운 장 — 색은 스타일이 정합니다'), action: () => showMenu(x, y, lookItems(wrap, index)) },
      ...note,
    ], [
      { label: t('장 복제'), hint: 'Ctrl+D', action: run('copy') },
      { label: t('장 앞으로 옮기기'), hint: 'Ctrl+Shift+PageUp', action: run('move', -1) },
      { label: t('장 뒤로 옮기기'), hint: 'Ctrl+Shift+PageDown', action: run('move', 1) },
    ], [
      { label: t('이 장을 템플릿으로 저장…'), tip: t('Lectern 전체에서 쓰는 템플릿이 됩니다'), action: run('save-template') },
    ], [
      { label: t('장 지우기'), action: run('delete') },
    ]) },
    ...(ai.length ? [{ label: t('{ai} 에게 이 장을', { ai: aiName() }), action: () => {}, sub: ai }] : []),
  ];
}

/**
 * 장과 장 사이(장 밖)를 우클릭했을 때 (D248): 그 자리에 새 장 — 앞뒤 장 사이면 '여기에 새 장…', 맨 위면 '맨 앞에', 맨 아래면 '맨 끝에'.
 * 슬라이드가 아니거나 고칠 수 없거나 장 위면 빈 배열
 */
function gapItems(view, target, y) {
  if (!view.classList.contains('lec-deck') || target?.closest?.('.lec-slide-wrap') || !linesEditable()) return [];
  const wraps = slideWraps(view);
  if (!wraps.length) return [];
  const after = wraps.filter((w) => w.getBoundingClientRect().bottom <= y).length;   // 우클릭한 곳 위에 있는 장의 수
  const add = after ? { op: 'add', index: after - 1 } : { op: 'add-before', index: 0 };
  const label = !after ? t('맨 앞에 새 장…') : after === wraps.length ? t('맨 끝에 새 장…') : t('여기에 새 장…');
  return [{ label, hint: after ? 'Ctrl+M' : 'Ctrl+Shift+M', tip: t('템플릿을 골라 이 자리에'), action: () => emit('slide-op', add) }];
}

/** 장 모양 (D247) — 이 장의 _class 줄의 lead(장 구분)·invert(어두운 장). 지금 모양은 화면의 section 에서 (이어진 class 도) */
function lookItems(wrap, index) {
  const cls = wrap.querySelector('section.lec-slide')?.classList;
  const lead = !!cls?.contains('lead');
  const dark = !!cls?.contains('invert');
  const set = (look, on) => () => emit('slide-op', { op: 'look', index, look, on });
  return [
    { header: t('이 장의 모양') },
    { label: t('보통'), current: !lead && !dark, action: set('normal', true) },
    { label: t('장 구분'), tip: t('표지처럼 가운데로 — 다시 고르면 끕니다'), current: lead, action: set('lead', !lead) },
    { label: t('어두운 장'), tip: t('스타일의 어두운 색으로 — 다시 고르면 끕니다'), current: dark, action: set('invert', !dark) },
  ];
}

/** 이 장을 AI 에게 (D243) — 그 장의 줄 자리를 담은 요청 글을 터미널에 (Enter 는 사람이 — D51) */
function slideAiItems(wrap) {
  const path = wrap.closest('.md-body')?.dataset.docPath || S.pane?.view?.dataset.docPath;
  const [a, b] = (wrap.dataset.lines || '').split('-').map(Number);
  if (!path || !a || !b) return [];
  const ref = lineRef(path, [a, b]);
  const tip = t('{ai} 에게 이 장의 줄 자리를 담은 요청 — 터미널에 (Enter 는 누르지 않음)', { ai: aiName() });
  const ask = (kind) => () => emit('term-paste', slidePrompt(kind, ref));
  return [
    { label: t('이 장 다듬기'), tip, action: ask('polish') },
    { label: t('두 장으로 나누기'), tip, action: ask('split') },
    { label: t('요점을 표·차트로'), tip, action: ask('visual') },
    { label: t('제목을 결론으로'), tip, action: ask('headline') },
  ];
}

/** 우클릭한 블록(없으면 문서)의 보통 메뉴 — 고른 글이 있으면 맨 위에 그 글. 슬라이드의 장 위면 장의 항목이 맨 위에 (D248) */
function blockMenu(e, view, el, selected, x, y) {
  const spot = spotlightItems(e.target);   // 절(슬라이드는 장) 하이라이트 / 하이라이트 해제
  const parts = lineMenuParts(e.target);   // 고치기: 여기서 편집·바꾸기·넣기, 표의 행과 열, 강조글, 절 (lineedit.js, D109·D248)
  const slide = view === $('#lec-view') ? slideItems(e.target, x, y, parts.note) : [];   // 슬라이드: 장 다루기 (D96)
  const deck = slide.length > 0;
  if (el && parts.over.length) parts.edit.unshift(...parts.over);   // 칸이 넘치면 그 일이 맨 위에
  let items = el ? blockItems(el, e.target, spot, parts, deck)
    : deck ? menuGroups(parts.over, parts.cell.length ? [{ label: t('칸'), sub: parts.cell, action: () => {} }] : [], spot)   // 장의 빈 곳: 고칠 줄이 없다
    : docItems(spot);
  if (!el && view === $('#lec-view')) {
    const gap = gapItems(view, e.target, y);   // 장과 장 사이의 빈 곳: 맨 위에 새 장, 그 아래는 문서의 메뉴(보내기 · 내보내기 · 더 보기) 그대로 (D248)
    if (gap.length) items = [items[0], '-', ...gap, ...items.slice(1)];
  }
  if (deck) items = menuGroups(slide, items);
  if (selected) {
    const range = selectionRange(view.ownerDocument.getSelection());
    const take = range ? takeParts(range, { kind: 'text', name: t('고른 글'), label: describe(selected.replace(/\s+/g, ' ')), text: selected, plain: true }, [t('고른 글 담기'), t('고른 글을 문서로 보내기…')]) : { main: [] };
    const at = items.findIndex((it) => typeof it === 'object' && !('header' in it));   // 첫 머리말(들) 다음에
    items.splice(Math.max(0, at), 0, { label: t('고른 글 복사'), tip: describe(selected), action: () => copyPlain(selected) }, ...take.main, '-');
  }
  // 표는 가로 스크롤 상자가 테두리를 잘라 내므로 상자에 표시한다
  const mark = el?.tagName === 'TABLE' ? el.closest('.table-wrap') || el : el;
  mark?.classList.add('lec-picked');
  showMenu(x, y, items, () => mark?.classList.remove('lec-picked'));
}

function onContextMenu(e) {
  // 편집 모드 (D54) — 아래의 숨은 화면이 아니라 편집기 것. 문서 탭 줄(D64)·모두 펼치기의 칸 머리(D73)는 #lec-panes 안에 있지만 자기 메뉴가 있다
  if (e.target.closest?.('.lec-editor, #lec-doctabs, .sp-head')) return;
  openMenu(e, $('#lec-view'), e.clientX, e.clientY);
}

/** html 문서(iframe) 안의 우클릭 (htmldoc.js 가 붙인다). iframe 안의 좌표를 화면 좌표로 바꾼다 */
export function frameContextMenu(e, frame) {
  const r = frame.getBoundingClientRect();
  if (viewing) {   // 보기 전용 (D269) — 복사만 (viewbar.js)
    emit('view-menu', { event: e, x: r.left + e.clientX, y: r.top + e.clientY });
    return;
  }
  openMenu(e, frame.contentDocument.body, r.left + e.clientX, r.top + e.clientY);
}

export function initDocMenu() {
  $('#lec-panes').addEventListener('contextmenu', onContextMenu);
  // 오른쪽 '슬라이드' 목록의 우클릭 (toc.js — D248): 그 장의 메뉴 (새 장·이 장·AI 에게)
  on('slide-menu', ({ index, x, y }) => {
    const view = $('#lec-view');
    const wrap = view && S.pane?.view === view ? slideWraps(view)[index] : null;
    if (!wrap) return;
    doc = S.pane?.source ?? null;
    menuAt = [x, y];
    const items = slideItems(wrap, x, y, lineMenuParts(wrap).note);
    if (items.length) showMenu(x, y, items);
  });
}
