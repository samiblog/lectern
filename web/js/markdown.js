// Markdown → HTML 변환 (markdown-it + 플러그인 + 수식 + mermaid·차트 코드 블록)
//
// vendor 전역: markdownit, markdownItAnchor, markdownitFootnote, markdownitTaskLists, hljs, katex

import { S } from './store.js';
import { slideRule, cellRule } from './slides.js';
import { marklistPlugin } from './marklist.js';
import { tocKind, isPageBreak } from './refs.js';
import { isTextboxOpen, isTextboxClose, textboxName } from './docops.js';
import { noteOfRow, noteTailOf, quoteOf } from './lineops.js';
import { tableMark, isTableCaption } from './tablemarks.js';
import { t } from './i18n.js';

const instances = new Map();

// 차트 코드 블록의 언어 이름 → 종류 (그리는 것은 charts.js, D56)
const CHART_LANGS = { 'vega-lite': 'vega-lite', vegalite: 'vega-lite', vega: 'vega', echarts: 'echarts', plotly: 'plotly', dot: 'dot', graphviz: 'dot' };

/** GitHub와 같은 규칙의 제목 앵커 (한글 유지). Claude가 쓴 '목차 링크'와 맞추기 위함. */
export function slugify(text) {
  return text.trim().toLowerCase()
    .replace(/[^\p{L}\p{M}\p{N}\p{Pc} -]/gu, '')
    .replace(/ /g, '-');
}

function highlight(code, lang) {
  const name = (lang || '').trim().toLowerCase();
  if (name && window.hljs?.getLanguage(name)) {
    try {
      return window.hljs.highlight(code, { language: name, ignoreIllegals: true }).value;
    } catch { /* 일반 텍스트로 표시 */ }
  }
  return '';
}

// ---------------------------------------------------------------------------
// 수식: $...$, $$...$$, \(...\), \[...\], ```math·latex·tex 코드 블록
//
// 원자재 리서치 문서에는 '$105/t' 같은 달러 표기가 많다. 그래서 pandoc 규칙을 따른다.
//   - 여는 $ 바로 뒤는 공백이 아니어야 함
//   - 닫는 $ 바로 앞은 공백이 아니어야 하고, 바로 뒤가 숫자면 안 됨
//   - 첫 번째 닫는 $ 후보가 규칙에 맞지 않으면 수식이 아님 (더 멀리 찾지 않음)
// 예) '$105에서 $110' → 수식 아님,  '$x_t = \beta$' → 수식
// ---------------------------------------------------------------------------

export function renderTex(tex, displayMode) {
  try {
    return window.katex.renderToString(tex, { displayMode, throwOnError: false, output: 'html', strict: 'ignore' });
  } catch {
    return `<code class="math-error">${tex.replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]))}</code>`;
  }
}

// ```math(GitHub)·```latex·```tex 코드 블록도 수식으로. Claude 는 식을 흔히 ```latex 블록에 쓴다.
// KaTeX 가 못 읽으면 코드 그대로 둔다 — LaTeX 문서 원문 예시는 \documentclass·\section·\item 같은 명령에서 걸린다.
const TEX_FENCES = new Set(['math', 'latex', 'tex']);

/** 코드 블록 속 식을 { tex, html } 로. 빈 줄로 나뉜 식은 따로 그린다 (TeX 도 수식 안의 빈 줄은 오류). 못 읽으면 null */
function fenceTex(content) {
  const parts = content.split(/\n\s*\n/)
    .map((s) => s.trim().replace(/^\$\$([\s\S]*)\$\$$|^\\\[([\s\S]*)\\\]$/, '$1$2').trim())   // 블록 안에 또 쓴 $$…$$, \[…\]
    .filter(Boolean);
  if (!parts.length) return null;
  try {
    const html = parts.map((t) => window.katex.renderToString(t, { displayMode: true, throwOnError: true, output: 'html', strict: 'ignore' }));
    return { tex: parts.join('\n\n'), html: html.join('') };
  } catch {
    return null;
  }
}

function mathInlineDollar(state, silent) {
  const src = state.src;
  const start = state.pos;
  if (src.charCodeAt(start) !== 0x24 /* $ */) return false;
  const display = src.charCodeAt(start + 1) === 0x24;
  const delim = display ? '$$' : '$';
  const from = start + delim.length;
  if (!display) {
    const next = src[from];
    if (!next || /\s/.test(next)) return false;
  }
  let end = from;
  for (;;) {
    end = src.indexOf(delim, end);
    if (end === -1) return false;
    if (src[end - 1] === '\\') { end += 1; continue; }
    break;
  }
  if (end === from) return false;
  if (!display) {
    if (/\s/.test(src[end - 1])) return false;
    if (/[0-9]/.test(src[end + 1] || '')) return false;
  }
  if (!silent) {
    const token = state.push(display ? 'math_display_inline' : 'math_inline', 'math', 0);
    token.content = src.slice(from, end);
    token.markup = delim;
  }
  state.pos = end + delim.length;
  return true;
}

function mathInlineParen(state, silent) {
  // \( ... \)  또는  \[ ... \]  — markdown-it의 escape 규칙보다 먼저 처리해야 한다
  const src = state.src;
  const start = state.pos;
  if (src.charCodeAt(start) !== 0x5c /* \ */) return false;
  const open = src[start + 1];
  if (open !== '(' && open !== '[') return false;
  const close = open === '(' ? '\\)' : '\\]';
  const end = src.indexOf(close, start + 2);
  if (end === -1 || end === start + 2) return false;
  // 마크다운의 \[ 는 대괄호를 글자로 쓰는 표기이기도 하다 ('원문은 \[판독 불확실\]로 표시').
  // 그래서 \[…\] 는 줄을 통째로 차지할 때만 수식이고, 한글·한자가 있는데 TeX 명령이 없으면 \(…\) 도 수식이 아니다
  if (open === '[') {
    const before = src.slice(src.lastIndexOf('\n', start - 1) + 1, start);
    const lineEnd = src.indexOf('\n', end);
    if (before.trim() || src.slice(end + 2, lineEnd === -1 ? src.length : lineEnd).trim()) return false;
  }
  const content = src.slice(start + 2, end);
  if (/[\p{Script=Hangul}\p{Script=Han}]/u.test(content) && !/\\[a-zA-Z]/.test(content)) return false;
  if (!silent) {
    const token = state.push(open === '(' ? 'math_inline' : 'math_display_inline', 'math', 0);
    token.content = content;
    token.markup = open === '(' ? '\\(' : '\\[';
  }
  state.pos = end + 2;
  return true;
}

function mathBlock(state, startLine, endLine, silent) {
  const begin = state.bMarks[startLine] + state.tShift[startLine];
  const max = state.eMarks[startLine];
  if (state.sCount[startLine] - state.blkIndent >= 4) return false;
  if (state.src.slice(begin, begin + 2) !== '$$') return false;

  const firstRest = state.src.slice(begin + 2, max);
  let content = '';
  let line = startLine;
  let found = false;

  const firstTrim = firstRest.trim();
  if (firstTrim.endsWith('$$') && firstTrim.length > 2) {
    content = firstTrim.slice(0, -2);            // $$ ... $$ 한 줄
    found = true;
  } else if (firstTrim.endsWith('$$')) {
    return false;
  } else {
    if (firstTrim) content = `${firstRest}\n`;
    for (line = startLine + 1; line < endLine; line++) {
      const s = state.bMarks[line] + state.tShift[line];
      const e = state.eMarks[line];
      const text = state.src.slice(s, e);
      if (text.trim().endsWith('$$')) {
        content += text.trim().slice(0, -2);
        found = true;
        break;
      }
      content += `${text}\n`;
    }
  }
  if (!found) return false;
  if (silent) return true;

  state.line = line + 1;
  const token = state.push('math_block', 'math', 0);
  token.block = true;
  token.content = content;
  token.map = [startLine, state.line];
  token.markup = '$$';
  return true;
}

function mathPlugin(md) {
  md.inline.ruler.before('escape', 'math_paren', mathInlineParen);
  md.inline.ruler.after('escape', 'math_dollar', mathInlineDollar);
  md.block.ruler.before('fence', 'math_block', mathBlock, { alt: ['paragraph', 'reference', 'blockquote', 'list'] });
  // KaTeX 는 output:'html' 이라 원래 TeX 이 화면에 남지 않는다. 우클릭 메뉴의 'LaTeX 복사'용으로 data-tex 에 둔다
  const tex = (t) => ` data-tex="${md.utils.escapeHtml(t.trim())}"`;
  md.renderer.rules.math_inline = (tokens, i) => (
    `<span class="math-inline"${tex(tokens[i].content)}>${renderTex(tokens[i].content, false)}</span>`);
  md.renderer.rules.math_display_inline = (tokens, i) => (
    `<span class="math-display"${tex(tokens[i].content)}>${renderTex(tokens[i].content, true)}</span>`);
  md.renderer.rules.math_block = (tokens, i, options, env, self) => (
    `<div class="math-block"${tex(tokens[i].content)}${self.renderAttrs(tokens[i])}>${renderTex(tokens[i].content, true)}</div>\n`);
  const fence = md.renderer.rules.fence;
  md.renderer.rules.fence = (tokens, i, options, env, self) => {
    const t = tokens[i];
    const m = TEX_FENCES.has(t.info.trim().split(/\s+/)[0].toLowerCase()) && fenceTex(t.content);
    return m ? `<div class="math-block"${tex(m.tex)}${self.renderAttrs(t)}>${m.html}</div>\n` : fence(tokens, i, options, env, self);
  };
}

/**
 * 블록마다 원문 줄 범위를 data-lines="시작-끝"(1부터, 끝 줄 포함)으로 단다.
 * 본문 우클릭 메뉴(docmenu.js)의 원문 복사·Claude용 위치 복사가 쓴다. env.lineOffset 은 떼어 낸 frontmatter 줄 수.
 */
function sourceLines(md) {
  md.core.ruler.push('source_lines', (state) => {
    const offset = state.env.lineOffset || 0;
    for (const t of state.tokens) {
      if (t.block && t.map && t.nesting !== -1) t.attrSet('data-lines', `${t.map[0] + 1 + offset}-${t.map[1] + offset}`);
    }
  });
}

/**
 * 문서 안의 목차 줄 (D121): 맨 바깥의 '[목차]'·'[표 목차]'·'[그림 목차]' 한 줄 단락을 빈 <nav class="lec-doctoc"> 로 바꾼다 — 채우는 것은 doc.js.
 * Lectern 슬라이드에서는 하지 않는다
 */
function docMarks(state) {
  if (state.env.deck) return;
  const offset = state.env.lineOffset || 0;
  const toks = state.tokens;
  for (let i = 0; i + 2 < toks.length; i++) {
    const open = toks[i];
    if (open.type !== 'paragraph_open' || open.level !== 0 || !open.map || toks[i + 1].type !== 'inline' || toks[i + 2].type !== 'paragraph_close') continue;
    const kind = tocKind(toks[i + 1].content);
    if (!kind) continue;
    const tok = new state.Token('html_block', '', 0);
    tok.block = true;
    tok.map = open.map;
    tok.content = `<nav class="lec-doctoc" data-toc="${kind}" data-lines="${open.map[0] + 1 + offset}-${open.map[1] + offset}"></nav>\n`;
    toks.splice(i, 3, tok);
  }
}

/**
 * 박스글 (D126): 맨 바깥의 '<!-- box -->' 줄부터 '<!-- /box -->' 줄까지를 <aside class="lec-textbox"> 로 감싼다 — 다른 뷰어에서는 주석이라 보통 글이다.
 * 닫는 줄이 없으면 다음 제목·각주 앞(없으면 끝)에서 닫는다. 첫 블록이 한 줄 문단이면 제목이다. 줄 범위는 여는 줄부터 끝까지 (docops.js 의 textboxesIn 과 같게).
 * Lectern 슬라이드에서는 하지 않는다
 */
function textboxMarks(state) {
  if (state.env.deck) return;
  const offset = state.env.lineOffset || 0;
  const toks = state.tokens;
  let open = null;   // 여는 토큰
  let last = 0;      // 안의 마지막 블록이 끝나는 줄 (닫는 줄이 없을 때)
  const block = (content, map) => {
    const tok = new state.Token('html_block', '', 0);
    tok.block = true;
    tok.map = map;
    tok.content = content;
    return tok;
  };
  const start = (tok) => {
    open = tok;
    last = tok.map[1];
  };
  const finish = (end) => {
    const name = textboxName(open.content.trim());   // 이름이 있는 박스글 (D145) — 지면 틀의 자리
    const slot = name ? ` data-slot="${name.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)}"` : '';
    open.content = `<aside class="lec-textbox"${slot} data-lines="${open.map[0] + 1 + offset}-${end + offset}">\n`;
    open = null;
  };
  for (let i = 0; i < toks.length; i++) {
    const tok = toks[i];
    if (tok.level !== 0) continue;
    const mark = tok.type === 'html_block' && tok.map ? tok.content.trim() : '';
    const opens = mark && isTextboxOpen(mark);
    if (open && (opens || tok.type === 'heading_open' || tok.type === 'footnote_block_open')) {   // 닫지 않은 박스글
      toks.splice(i, 0, block('</aside>\n', null));
      finish(last);
      i += 1;
    }
    if (opens) {
      start(tok);
      const next = toks[i + 1];
      if (next?.type === 'paragraph_open' && next.map && next.map[1] - next.map[0] === 1 && !/^!\[/.test(toks[i + 2]?.content ?? '')) next.attrJoin('class', 'lec-textbox-title');
    } else if (open && mark && isTextboxClose(mark)) {
      tok.content = '</aside>\n';
      finish(tok.map[1]);
    } else if (open && tok.map) last = Math.max(last, tok.map[1]);
  }
  if (open) {
    toks.push(block('</aside>\n', null));
    finish(last);
  }
}

/**
 * 표 스타일 줄 (D267 — tablemarks.js): 표마다 듣는 번호를 data-ts 로 단다 — 바로 위(캡션을 건너서도)의 '<!-- 표: 스타일 4 -->', 없으면 문서의 처음
 * '<!-- 모든 표: 스타일 2 -->'. 둘 다 없으면 달지 않는다 (설정의 것 — tablestyles.js 의 styleTable). 슬라이드에서는 하지 않는다
 */
function tableMarks(state) {
  if (state.env.deck) return;
  const toks = state.tokens;
  const marks = toks.map((x) => (x.type === 'html_block' ? tableMark(x.content.trim()) : null));
  if (!marks.some(Boolean)) return;
  const all = marks.find((m) => m?.all)?.n || 0;
  let own = 0;
  for (let i = 0; i < toks.length; i++) {
    const x = toks[i];
    if (marks[i]) {
      if (!marks[i].all) own = marks[i].n;
    } else if (own && x.type === 'paragraph_open' && toks[i + 1]?.type === 'inline' && isTableCaption(toks[i + 1].content)) i += 2;   // 표시와 표 사이의 캡션
    else {
      if (x.type === 'table_open' && (own || all)) x.attrSet('data-ts', String(own || all));
      if (x.nesting !== -1) own = 0;
    }
  }
}

/**
 * 표에 붙여 쓴 주·자료 줄 (D227): Markdown 은 표 바로 아래에 빈 줄 없이 쓴 줄을 표의 행으로 읽어 글이 첫 칸에 들어가고 첫 열이 넓어진다.
 * 표의 끝 행 가운데 주·자료 줄(lineops.js 의 noteTailOf — '주: …'·'자료: …' 줄과 그 이어 쓴 줄, 첫 칸에만 그 글을 넣은 행)을 표 뒤의 문단으로 꺼낸다 —
 * 원문은 그대로, 그릴 때만. 줄마다 한 문단(이어 쓴 줄은 앞 문단에)이고 줄 범위도 그 줄이다. inline 전에 돌아 링크·서식은 보통 문단처럼 읽힌다
 */
function tableNotes(state) {
  const toks = state.tokens;
  const src = state.src.split('\n');
  for (let i = toks.length - 1; i >= 0; i--) {
    if (toks[i].type !== 'table_open') continue;
    const open = toks[i];
    const end = toks.findIndex((x, k) => k > i && x.type === 'table_close' && x.level === open.level);
    const body = toks.findIndex((x, k) => k > i && k < end && x.type === 'tbody_open');
    if (end < 0 || body < 0) continue;
    const rows = [];   // 본문 행의 tr_open 자리
    for (let k = body + 1; k < end; k++) if (toks[k].type === 'tr_open' && toks[k].map) rows.push(k);
    const at = noteTailOf(rows.map((k) => src[toks[k].map[0]] ?? ''));
    if (at < 0) continue;
    const paras = [];   // [{from, to, text}]
    for (const k of rows.slice(at)) {
      const line = toks[k].map[0];
      const note = noteOfRow(src[line]);
      if (note != null || !paras.length) paras.push({ from: line, to: line + 1, text: note ?? '' });
      else {
        const p = paras.at(-1);
        p.to = line + 1;
        p.text += `\n${src[line].slice(quoteOf(src[line]).length).trim()}`;
      }
    }
    const first = paras[0].from;
    const made = paras.flatMap((p) => {
      const po = new state.Token('paragraph_open', 'p', 1);
      const text = new state.Token('inline', '', 0);
      const pc = new state.Token('paragraph_close', 'p', -1);
      po.block = true;
      po.map = [p.from, p.to];
      po.level = open.level;
      text.block = true;
      text.map = [p.from, p.to];
      text.level = open.level + 1;
      text.content = p.text;
      text.children = [];
      pc.block = true;
      pc.level = open.level;
      return [po, text, pc];
    });
    open.map = [open.map[0], first];
    const close = toks.findIndex((x, k) => k > body && k < end && x.type === 'tbody_close');
    toks.splice(end + 1, 0, ...made);   // 뒤에서부터 고친다 — 앞의 자리가 그대로다
    if (at === 0) toks.splice(body, close - body + 1);   // 본문 행이 모두 주·자료 줄 — 머리행만 남는다
    else {
      toks[body].map = [toks[body].map[0], first];
      toks.splice(rows[at], close - rows[at]);
    }
  }
}

// ---------------------------------------------------------------------------

function create(math, breaks) {
  const md = window.markdownit({ html: true, linkify: true, typographer: false, breaks, highlight });
  // 기본값은 file: 링크를 글자로 남긴다. 프로젝트 안의 file:///C:/... 는 doc.js 가 상대경로로 바꾸고 밖은 막으므로 허용한다 (2-2)
  const validate = md.validateLink;
  md.validateLink = (url) => /^\s*file:/i.test(url) || validate(url);
  md.use(window.markdownitFootnote)
    .use(window.markdownitTaskLists, { enabled: false })
    .use(window.markdownItAnchor, { slugify, tabIndex: false });
  if (math) md.use(mathPlugin);
  md.use(marklistPlugin);   // 글머리 글자 목록 □ > ○ > - > · (D192 — 슬라이드에서는 하지 않는다)
  md.core.ruler.after('block', 'lec_table_notes', tableNotes);   // 표에 붙여 쓴 주·자료 줄을 표 뒤의 문단으로 (D227) — inline 전에
  md.use(sourceLines);
  md.core.ruler.push('lec_doc_marks', docMarks);   // 문서 안 목차 줄 (D121) — source_lines 뒤에 (줄 범위는 스스로 단다)
  md.core.ruler.push('lec_table_marks', tableMarks);   // 표 스타일 줄 (D267)
  md.core.ruler.push('lec_textbox', textboxMarks);   // 박스글 (D126)
  // 쪽 나눔 줄 (D121): 화면에는 점선과 '쪽 나눔', 인쇄에서는 쪽이 바뀐다 (base.css). 다른 뷰어에서는 빈 div 라 보이지 않는다
  const htmlBlock = md.renderer.rules.html_block;
  md.renderer.rules.html_block = (tokens, i, options, env, self) => (!env.deck && isPageBreak(tokens[i].content)
    ? `<div class="lec-pagebreak" role="separator"${self.renderAttrs(tokens[i])}><span>${md.utils.escapeHtml(t('쪽 나눔'))}</span></div>\n`
    : htmlBlock(tokens, i, options, env, self));
  md.block.ruler.before('fence', 'lec_cell', cellRule, { alt: ['paragraph', 'reference', 'blockquote', 'list'] });   // 슬라이드의 칸 ::: 이름
  md.core.ruler.push('lec_slides', slideRule);   // Lectern 슬라이드면 줄(---)마다 슬라이드로 (slides.js, D59 — env.deck 이 있을 때만)

  // ```mermaid 와 차트(```vega-lite·```vega·```echarts·```dot — charts.js, D56)는 코드 하이라이트 대신 다이어그램 자리표시로
  const fence = md.renderer.rules.fence;
  md.renderer.rules.fence = (tokens, idx, options, env, self) => {
    const lang = tokens[idx].info.trim().split(/\s+/)[0].toLowerCase();
    const body = md.utils.escapeHtml(tokens[idx].content);
    if (lang === 'mermaid') return `<pre class="mermaid"${self.renderAttrs(tokens[idx])}>${body}</pre>\n`;
    if (CHART_LANGS[lang]) return `<pre class="lec-chart" data-chart="${CHART_LANGS[lang]}"${self.renderAttrs(tokens[idx])}>${body}</pre>\n`;
    return fence(tokens, idx, options, env, self);
  };
  return md;
}

/** 맨 앞의 YAML frontmatter(--- ... ---)를 떼어 낸다. lineOffset 은 떼어 낸 줄 수. */
export function splitFrontMatter(text) {
  const m = /^﻿?---[ \t]*\r?\n([\s\S]*?)\r?\n(?:---|\.\.\.)[ \t]*(?:\r?\n|$)/.exec(text);
  if (!m) return { frontMatter: null, body: text, lineOffset: 0 };
  return { frontMatter: m[1], body: text.slice(m[0].length), lineOffset: (m[0].match(/\n/g) || []).length };
}

/** deck: Lectern 슬라이드의 설정 (slides.js 의 readDeck) — 있으면 슬라이드로 감싸 그린다 */
export function renderMarkdown(text, { math = true, deck = null, cells = false } = {}) {
  const { frontMatter, body, lineOffset } = splitFrontMatter(text);
  const breaks = S.config?.md_breaks !== false;   // 문단 안의 줄바꿈 (D93 — Word 의 Shift+Enter 처럼 보인다)
  const key = `${math ? 'math' : 'plain'}-${breaks}`;
  if (!instances.has(key)) instances.set(key, create(math, breaks));
  return { html: instances.get(key).render(body, { lineOffset, deck, cells }), frontMatter };
}
