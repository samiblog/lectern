// 문서를 나무로 읽는다 (D262, DOM 없음): 제목과 목록의 수준이 가지가 되고, 문단·표·그림·차트·박스글도 제자리의 가지가 된다. 마인드맵 보기(docmap.js)가 그린다.
// 따로 적는 그림이 아니라 원문의 줄에서 바로 짓는다 — 가지마다 원문의 줄(a~b)을 갖고 있어 글과 어긋나지 않는다. 규칙 시험은 tools/edges/doctree_cases.js.
//
// - 가운데(root)는 문서의 제목 — '#' 제목이 맨 앞에 하나뿐이면 그것, 아니면 name(파일 이름)이고 '#' 제목들은 그 아래 가지다.
// - 절 안의 글은 하위 절보다 먼저 온다 (원문의 차례 그대로다). 수준을 건너뛴 제목(## 다음 ####)은 바로 위의 낮은 수준 아래에.
// - 목록은 들여쓰기로, 글머리 글자 목록(□ ○ - · — D192)은 글자의 차례로 수준을 정한다. 빈 줄로 띄어 쓴 □ · ○ 도 그 아래 '-' 목록도 이어진 것으로 본다.
//   묶음에 하나뿐인 □ 는 작은 제목처럼 읽는다 — 다음 □ 나 제목까지의 글·표가 그 아래다. □ 를 여럿 이어 쓴 묶음은 보통 목록이라, 뒤의 글은 목록 밖이다.
// - 표·차트·그림·코드는 캡션과 바로 아래의 주·자료 줄까지 가지 하나다. 강조글·인용도 하나, 박스글은 제목이 가지이고 안의 글이 그 아래.
// - 목차 줄·가로줄·쪽 나눔·주석은 뺀다. 문서 끝의 각주는 모아서 가지 하나(notes).

import { blocksOf, fencesOf, fenceAt, itemOf, isBlank, quoteOf, tableIn, SOURCE } from './lineops.js';
import { headLevel, bareText, textboxesIn, isTextboxOpen, isTextboxClose } from './docops.js';
import { captionAt, tocKind, isPageBreak } from './refs.js';
import { RANKS, markOf, markText } from './marklist.js';
import { spansOf, visibleOf } from './inlinefmt.js';
import { markAbove } from './tablemarks.js';
import { subtitleOf, titleLine } from './subtitle.js';

const COMMENT = /^[ \t]*<!--.*-->[ \t]*$/;
const COMMENT_OPEN = /^[ \t]*<!--(?!.*-->)/;
const RULE = /^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$/;
const FOOTNOTE = /^ {0,3}\[\^[^\]]+\]:/;
const IMAGE = /^\s*!\[([^\]]*)\]\((?:<([^>]*)>|([^)\s]*))(?:\s+"[^"]*")?\)(?:\{[^}]*\})?\s*$/;
const QUOTED = /^[ \t]*>/;
const ALERT = /^\[!([A-Za-z]+)\]\s*/;
const FENCE_LANG = /^[ \t]*(?:`{3,}|~{3,})[ \t]*([\w-]*)/;
const CHARTS = new Set(['vega-lite', 'vegalite', 'vega', 'echarts', 'plotly']);
const DIAGRAMS = new Set(['mermaid', 'dot', 'graphviz']);
const FORMULAS = new Set(['math', 'latex', 'tex', 'katex']);
/** \\[ … \\] 로 쓴 수식 문단 */
const DISPLAY = /^\s*(?:\\\[([\s\S]*?)\\\]|\$\$((?:(?!\$\$)[\s\S])+?)\$\$)\s*$/;   // 한 문단으로 쓴 \[…\] 와 $$…$$
const UNDERLINE = /^ {0,3}(=+|-+)\s*$/;   // 글 바로 아래의 === · --- 는 그 글을 제목으로 만든다 (문서가 그리는 대로 — 빈 줄을 두지 않은 가로줄도)
const NOTE_REF = '\uE000';   // 가지의 글에서 각주 표시가 있던 자리 (runsOf 가 번호의 조각으로)
/** 글머리 글자 목록을 여는 글자 (marklist.js 와 같게 — '-' 는 Markdown 목록이 먼저) */
const MARKS = RANKS[0] + RANKS[1] + RANKS[3];
/** 캡션·자료 줄이 딸리는 가지 */
export const EXHIBITS = new Set(['table', 'chart', 'diagram', 'figure', 'code', 'math']);

const indentOf = (s) => {
  let w = 0;
  for (const c of /^[ \t]*/.exec(s)[0]) w += c === '\t' ? 4 - (w % 4) : 1;
  return w;
};
const squeeze = (s) => s.replace(/\s+/g, ' ').trim();
const isMarkLine = (s) => MARKS.includes(markText(s.trim())[0] ?? '\0') && !!markOf(markText(s.trim()));

/** 표의 머리행 → '분기 · 평균' (캡션이 없는 표의 이름) */
const headCells = (s) => s.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map((c) => squeeze(visibleOf(c).text)).filter(Boolean).slice(0, 4).join(' · ');

/**
 * 원문의 줄 → 나무. 가지: {i(문서 차례), kind, a, b(자기 줄 — 하위 가지는 뺀다), end(하위 가지까지의 끝 줄), text(원문의 글 — 표시가 들어 있다),
 * level(제목의 수준), task('x'·' '), caption(캡션을 쓴 것), lang·name·alert, children}.
 * 문서 제목이 없는 root 의 a·b 는 0. root 의 sub: 부제 (있을 때만 — D266).
 * kind: root · head · item · para · quote · box(강조글) · textbox · table · chart · diagram · figure · code · math · notes
 * @param {string[]} lines
 * @param {{name?: string}} [opts] name: '#' 제목이 없거나 여럿일 때 가운데의 이름
 */
export function docTree(lines, { name = '' } = {}) {
  const blocks = blocksOf(lines);
  const fences = fencesOf(lines);
  const boxes = textboxesIn(lines);
  const h1 = blocks.filter((x) => x.kind === 'heading' && headLevel(lines[x.a - 1]) === 1);
  const firstHead = blocks.find((x) => x.kind === 'heading');
  const title = h1.length === 1 && h1[0] === firstHead ? h1[0] : null;
  const root = { kind: 'root', a: title?.a ?? 0, b: title?.a ?? 0, text: (title && bareText(lines[title.a - 1])) || name, level: 0, children: [] };
  const sub = titleLine(lines) ? subtitleOf(lines)?.text : '';
  if (sub) root.sub = sub;   // 부제 (D266) — 가운데 제목의 둘째 줄

  // 글머리 글자의 수준 — 문서가 쓴 차례만 센다 (marklist.js 의 markLevels 와 같게)
  const ranks = new Set();
  for (const blk of blocks) {
    if (blk.kind !== 'text' || !isMarkLine(lines[blk.a - 1])) continue;
    for (let n = blk.a; n <= blk.b; n++) {
      const rank = markOf(markText(lines[n - 1].trim()))?.rank ?? -1;
      if (rank >= 0) ranks.add(rank);
    }
  }
  const used = [...ranks].sort();

  let heads = [{ level: 0, node: root }];   // 제목의 쌓임
  let items = [];    // 열린 Markdown 목록 항목 [{width, content, node}]
  let marks = [];    // 열린 글머리 글자 항목 [{level, node, head(작은 제목처럼 쓴 □)}]
  let box = null;    // 지금 박스글 {end, node}
  let last = null;   // 바로 앞에 더한 가지 — 자료 줄·아래 캡션이 딸릴 곳
  let cap = null;    // 아직 표·그림을 만나지 못한 캡션 {n, text, at(들어갈 곳)}
  let notes = null;
  let skip = 0;      // 이 줄까지는 이미 읽었다

  const base = () => box?.node ?? heads.at(-1).node;
  /** 들여 쓴 폭 w 의 글이 든 Markdown 목록 항목 — 열린 항목의 안쪽이 아니면 null */
  const itemAt = (w) => {
    while (items.length && w < items.at(-1).content) items.pop();
    return items.at(-1)?.node ?? null;
  };
  /** 들여 쓴 폭 w 의 글·표가 들어갈 곳 — 그 항목, 작은 제목처럼 쓴 □, 아니면 절 */
  const holder = (w) => {
    const item = itemAt(w);
    if (item) return item;
    marks = marks[0]?.head ? marks.slice(0, 1) : [];
    return marks[0]?.node ?? base();
  };
  /** 가지 last 바로 아래(사이에 빈 줄만)의 줄인지 */
  const under = (n) => !!last && EXHIBITS.has(last.kind) && lines.slice(last.b, n - 1).every((s) => !s.trim());
  const put = (parent, node) => {
    parent.children.push(node);
    last = node;
    return node;
  };
  /** 표·그림을 만나지 못한 캡션은 문단이다 */
  const flush = () => {
    if (!cap) return;
    const c = cap;
    cap = null;
    put(c.at, { kind: 'para', a: c.n, b: c.n, text: c.text, children: [] });
  };
  const exhibit = (parent, node) => {
    if (cap) {
      node.a = cap.n;
      node.caption = cap.text;
      cap = null;
    }
    return put(parent, { ...node, children: [] });
  };
  const closeLists = () => {
    items = [];
    marks = [];
  };

  for (const blk of blocks) {
    if (blk.kind === 'front' || blk === title || blk.b <= skip) continue;
    if (box && blk.a > box.end) {
      flush();
      box = null;
      closeLists();
    }
    if (blk.kind === 'heading') {
      flush();
      closeLists();
      const level = headLevel(lines[blk.a - 1]);
      while (heads.length > 1 && heads.at(-1).level >= level) heads.pop();
      const node = put(base(), { kind: 'head', a: blk.a, b: blk.a, level, text: bareText(lines[blk.a - 1]), children: [] });
      heads.push({ level, node });
      continue;
    }
    if (blk.kind === 'fence') {
      const s = lines[blk.a - 1];
      const at = holder(indentOf(s));
      const lang = /\$\$/.test(s) ? '' : (FENCE_LANG.exec(s)?.[1] ?? '').toLowerCase();
      const inner = lines.slice(blk.a, blk.b - 1);
      const kind = /^\s*\$\$/.test(s) || FORMULAS.has(lang) ? 'math' : CHARTS.has(lang) ? 'chart' : DIAGRAMS.has(lang) ? 'diagram' : 'code';
      const text = kind === 'math' ? inner.join('\n').trim() : kind === 'chart' ? /"title"\s*:\s*(?:\{\s*"text"\s*:\s*)?"((?:[^"\\]|\\.)*)"/.exec(inner.join('\n'))?.[1] ?? ''
        : kind === 'code' ? squeeze(inner.find((x) => x.trim()) ?? '') : '';
      exhibit(at, { kind, a: blk.a, b: blk.b, lang, text });
      continue;
    }
    if (blk.kind === 'wall') continue;
    const table = tableIn(lines, blk);
    let n = Math.max(blk.a, skip + 1);
    while (n <= blk.b) {
      const s = lines[n - 1];
      if (COMMENT_OPEN.test(s)) {   // 여러 줄 주석 — 닫는 줄까지
        let end = n;
        while (end < lines.length && !lines[end - 1].includes('-->')) end += 1;
        skip = end;
        n = end + 1;
        continue;
      }
      if (isTextboxOpen(s) && !fenceAt(fences, n)) {
        flush();
        closeLists();
        const span = boxes.find((x) => x.a === n);
        let first = n + 1;   // 제목 — 안의 첫 글 줄이 캡션이거나 통째로 굵은 줄일 때
        while (first < (span?.end ?? n) && !lines[first - 1].trim()) first += 1;
        const head = lines[first - 1] ?? '';
        const titled = span && first <= span.end && (captionAt(head) || /^\s*\*\*[^*]+\*\*\s*$/.test(head));
        const node = put(heads.at(-1).node, { kind: 'textbox', a: n, b: titled ? first : n, text: titled ? squeeze(head) : '', children: [] });
        box = { end: span?.end ?? n, node };
        n = titled ? first + 1 : n + 1;
        if (titled) skip = Math.max(skip, first);
        continue;
      }
      if (isBlank(s) && !QUOTED.test(s) || COMMENT.test(s) || isTextboxClose(s) || RULE.test(s) || tocKind(s) || isPageBreak(s)) {
        n += 1;
        continue;
      }
      if (table && n === table.head) {
        let end = n + 1;   // 표는 빈 줄까지 — 목록 항목·인용·주석·제목이 끊는다
        while (end < blk.b && !itemOf(lines[end]) && !QUOTED.test(lines[end]) && !/^\s*<!--/.test(lines[end]) && !headLevel(lines[end])) end += 1;
        const node = exhibit(holder(indentOf(s)), { kind: 'table', a: n, b: end, text: headCells(s) });
        const mark = markAbove(lines, node.a);   // 표 스타일 줄(D267)은 표와 함께 옮기고 지운다 — 화면에는 없는 줄이라 갈 곳(at)은 따로
        if (mark) Object.assign(node, { a: mark, at: node.a });
        n = end + 1;
        continue;
      }
      if (QUOTED.test(s)) {   // 강조글·인용 — '>' 만 있는 줄로 나뉜 것도 하나로
        let end = n;
        while (end < lines.length && QUOTED.test(lines[end])) end += 1;
        const body = lines.slice(n - 1, end).map((x) => x.slice(quoteOf(x).length));
        const alert = ALERT.exec(body[0].trim());
        if (alert) body[0] = body[0].trim().slice(alert[0].length);
        const lead = alert && body[0].trim() && body.length > 1 ? squeeze(body[0]) : '';   // 표시 옆에 쓴 줄은 제목처럼 읽는다
        if (lead) body[0] = '';
        const from = body.findIndex((x) => x.trim());
        const stop = body.findIndex((x, i) => i > from && !x.trim());
        flush();
        put(holder(indentOf(s)), { kind: alert ? 'box' : 'quote', a: n, b: end, alert: alert?.[1].toUpperCase() ?? '', ...(lead ? { lead } : {}), text: from < 0 ? '' : joined(body.slice(from, stop < 0 ? undefined : stop)), children: [] });
        skip = end;
        n = end + 1;
        continue;
      }
      if (FOOTNOTE.test(s)) {
        flush();
        let end = n;
        while (end < blk.b && end + 1 !== table?.head && !FOOTNOTE.test(lines[end])) end += 1;
        if (!notes) notes = { kind: 'notes', a: n, b: end, count: 0, text: '', children: [] };
        notes.count += 1;
        notes.b = Math.max(notes.b, end);
        n = end + 1;
        continue;
      }
      if (n === blk.a && isMarkLine(s) && !itemAt(indentOf(s))) {   // 글머리 글자 묶음 — 블록 끝까지, 머리 글자가 없는 줄은 이어 쓴 줄
        flush();
        const single = lines.slice(n - 1, blk.b).filter((x) => markOf(markText(x.trim()))?.rank === 0).length === 1;
        let above = 0;
        let node = null;
        for (; n <= blk.b && !COMMENT.test(lines[n - 1]) && n !== table?.head; n++) {
          const line = lines[n - 1].trim().replace(/^\u3000+/, '');
          const text = markText(line);
          const mark = markOf(text);
          if (!mark) {
            if (node) {
              node.text = `${node.text} ${line}`;
              node.b = n;
            }
            continue;
          }
          const wrap = /^(?:\*\*|__|\*|_)(?=\S)/.exec(line)?.[0] ?? '';   // '**□ 제목**' — 뗀 여는 표시를 글에 돌려준다 ('**ㅇ** 글' 은 짝째 뗐다)
          const level = mark.rank >= 0 ? used.indexOf(mark.rank) : above + 1;
          if (mark.rank >= 0) above = level;
          while (marks.length && marks.at(-1).level >= level) marks.pop();
          node = put(marks.at(-1)?.node ?? base(), { kind: 'item', a: n, b: n, mark: mark.prefix.trim(), text: `${wrap && line === wrap + text ? wrap : ''}${text.slice(mark.prefix.length)}`, children: [] });
          marks.push({ level, node, head: single && mark.rank === 0 });
        }
        continue;
      }
      const it = itemOf(s);
      if (it) {
        flush();
        itemAt(it.width);
        let end = n;   // 이어 쓴 줄 — 다음 항목·빈 줄·표·주석 앞까지
        while (end < blk.b && end + 1 !== table?.head && !itemOf(lines[end]) && !COMMENT.test(lines[end]) && !RULE.test(lines[end])) end += 1;
        // □ · ○ 아래에 빈 줄을 두고 쓴 '-' 목록은 그 항목의 하위다 (보고서의 차례 □ > ○ > - > ·)
        if (!items.length && it.marker === '-') while (marks.length && marks.at(-1).node.mark && !(RANKS[0] + RANKS[1]).includes(marks.at(-1).node.mark)) marks.pop();
        else if (!items.length) marks = marks[0]?.head ? marks.slice(0, 1) : [];
        const parent = items.at(-1)?.node ?? marks.at(-1)?.node ?? base();
        const node = put(parent, { kind: 'item', a: n, b: end, text: joined([it.text, ...lines.slice(n, end)]), children: [], ...(it.ordered ? { num: `${it.num}${it.delim}` } : {}), ...(it.task ? { task: it.task[1] === ' ' ? ' ' : 'x' } : {}) });
        items.push({ width: it.width, content: it.content, node });
        n = end + 1;
        continue;
      }
      if (captionAt(s) && (n === blk.b || n + 1 === table?.head)) {
        if (!cap && under(n) && !last.caption && n === blk.a && !(blocks[blocks.indexOf(blk) + 1] && startsExhibit(blocks[blocks.indexOf(blk) + 1]))) {   // 아래에 쓴 캡션
          last.caption = squeeze(s);
          last.b = n;
        } else {
          flush();
          cap = { n, text: squeeze(s), at: holder(indentOf(s)) };
        }
        n += 1;
        continue;
      }
      if (SOURCE.test(s) && under(n) && !cap) {   // 표·그림 아래의 주·자료 줄
        let end = n;
        while (end < blk.b && end + 1 !== table?.head) end += 1;
        last.b = end;
        n = end + 1;
        continue;
      }
      const img = IMAGE.exec(s);
      if (img) {
        const src = img[2] ?? img[3] ?? '';
        exhibit(holder(indentOf(s)), { kind: 'figure', a: n, b: n, text: squeeze(img[1]), name: src.split(/[?#]/)[0].split(/[/\\]/).pop() });
        n += 1;
        continue;
      }
      let end = n;   // 문단 — 항목·표·캡션·주석·인용 앞까지
      while (end < blk.b && !(end > n && UNDERLINE.test(lines[end - 1])) && end + 1 !== table?.head && (!itemOf(lines[end]) || UNDERLINE.test(lines[end])) && !COMMENT.test(lines[end]) && !IMAGE.test(lines[end]) && !isTextboxOpen(lines[end])
        && !(captionAt(lines[end]) && (end + 1 === blk.b || end + 2 === table?.head))) end += 1;
      const text = joined(lines.slice(n - 1, end));
      const line = end > n && !itemAt(indentOf(s)) && UNDERLINE.exec(lines[end - 1]);
      if (line) {
        flush();
        closeLists();
        const level = line[1][0] === '=' ? 1 : 2;
        while (heads.length > 1 && heads.at(-1).level >= level) heads.pop();
        const node = put(base(), { kind: 'head', a: n, b: end, level, text: joined(lines.slice(n - 1, end - 1)), children: [] });
        heads.push({ level, node });
        n = end + 1;
        continue;
      }
      const at = holder(indentOf(s));
      const formula = DISPLAY.exec(lines.slice(n - 1, end).join('\n'));
      if (formula) {
        exhibit(at, { kind: 'math', a: n, b: end, text: (formula[1] ?? formula[2]).trim() });
        n = end + 1;
        continue;
      }
      if (visibleText(text)) {
        flush();
        put(at, { kind: 'para', a: n, b: end, text, children: [] });
      }
      n = end + 1;
    }
  }
  flush();
  if (notes) {
    root.children.push(notes);
    notes.refs = noteOrder(lines);
  }

  /** 다음 블록이 표·그림이면 캡션은 그것의 것이다 */
  function startsExhibit(next) {
    if (next.kind === 'fence') return true;
    return next.kind === 'text' && (tableIn(lines, next)?.head === next.a || IMAGE.test(lines[next.a - 1]));
  }

  let i = 0;
  const finish = (node) => {
    node.i = i;
    i += 1;
    node.end = node.b;
    for (const c of node.children) node.end = Math.max(node.end, finish(c));
    return node.end;
  };
  finish(root);
  return root;
}

/** 이어 쓴 줄들을 한 줄로 */
function joined(list) {
  return squeeze(list.map((s) => s.trim()).join(' '));
}

/** 나무의 가지들을 문서 차례로 */
export function flatten(root) {
  const out = [];
  const walk = (node, parent) => {
    out.push({ node, parent });
    for (const c of node.children) walk(c, node);
  };
  walk(root, null);
  return out;
}

/** 줄 line 을 보여 주는 가지 — 그 줄을 가진 것, 없으면(빈 줄) 바로 앞의 것, 그것도 없으면 가운데 */
export function nodeAtLine(root, line) {
  let found = root;
  for (const { node } of flatten(root)) if (node.a && node.a <= line && (node.a >= found.a || found.a > line)) found = node;
  return found;
}

// ---- 가지의 글 --------------------------------------------------------------------------------------

const MATH = /(?<![\\$\w])\$(?![\s$])((?:[^$\\\n]|\\.)+?)(?<!\s)\$(?![\d$])/g;

/** 화면에 보일 글로 다듬는다 — 각주 표시·그림·서식이 아닌 HTML 을 걷고 \(…\) 수식은 $…$ 로. 코드 표시(`…`) 안은 그대로 */
const TIDY = /(`+)(?:(?!\1)[\s\S])+?\1(?!`)|\[\^[^\]]+\]|!\[([^\]]*)\]\([^)]*\)(?:\{[^}]*\})?|\\\((.+?)\\\)|<br\s*\/?>|<!--.*?-->|<(?!\/?mark\b|\/?span\b)\/?[a-zA-Z][^>]*>/gi;
const cleaned = (raw, ref = /** @type {(id: string) => string} */ (() => '')) => knownTags(raw.replace(TIDY, (all, ticks, alt, tex) => (ticks ? all : alt != null ? alt : tex != null ? `$${tex.trim()}$` : /^<br/i.test(all) ? ' ' : all.startsWith('[^') ? ref(all.slice(2, -1)) : '')));

/** 서식으로 읽지 못하는 <span …>·<mark …> 은 글만 남긴다 (다른 곳에서 가져온 글의 '<span style="color:#c00">') — 모르는 속성의 mark 는 보통 형광펜으로 */
function knownTags(src) {
  if (!/<\/?(?:mark|span)\b/i.test(src)) return src;
  const sweep = (text, re, to) => {
    const spans = spansOf(text);
    return text.replace(re, (tag, at) => (spans.some((s) => (s.kind === 'code' ? at >= s.oa && at < s.cb : (at >= s.oa && at < s.a) || (at >= s.b && at < s.cb))) ? tag : to));
  };
  return sweep(sweep(src, /<mark\b[^>]*>/gi, '<mark>'), /<\/?(?:mark|span)\b[^>]*>/gi, '');
}

/** 각주의 번호 — 문서가 그리는 것처럼 본문에서 처음 나온 차례로 (풀이가 있는 것만): {이름: 번호} */
function noteOrder(lines) {
  const code = fencesOf(lines);
  const known = new Set(lines.map((s) => /^ {0,3}\[\^([^\]]+)\]:/.exec(s)?.[1]).filter(Boolean));
  const out = {};
  lines.forEach((s, i) => {
    if (fenceAt(code, i + 1) || FOOTNOTE.test(s)) return;
    for (const [, ticks, id] of s.matchAll(/(`+)(?:(?!\1).)+?\1(?!`)|\[\^([^\]]+)\]/g)) if (!ticks && known.has(id) && !(id in out)) out[id] = Object.keys(out).length + 1;
  });
  return out;
}

/** 서식을 걷은 글 */
export const visibleText = (raw) => squeeze(visibleOf(cleaned(raw)).text);

/** 첫 문장이 끝나는 자리 (글자 수) — 문장이 하나뿐이면 글의 끝. '3.5'·'1. 제목'·'vs. ' 에서는 끊지 않는다 */
export function firstSentence(text) {
  for (const m of text.matchAll(/[.!?。？！]["'”’」』)\]\uE000]*(?=\s)/g)) {
    const at = m.index + m[0].length;
    const before = text.slice(0, m.index);
    if (at < 5 || /(?:^|\s)\(?(?:\d{1,3}|[A-Za-z가-힣]|vs|al|cf|no|fig|dr|mr|ms|mrs|st|e\.g|i\.e|etc|pp|vol)$/i.test(before) && m[0][0] === '.') continue;
    return at;
  }
  return text.length;
}

/**
 * 원문의 글 → 그릴 조각 {runs: [{s, bold?, italic?, strike?, code?, mark?, color?} | {tex} | {note(각주의 이름)}], more(뒤가 더 있는지)}.
 * sentence 면 첫 문장까지만, max 는 글자 수의 끝 (낱말 사이에서 끊는다). 수식($…$)은 조각 하나로.
 * @param {string} raw
 * @param {{max?: number, sentence?: boolean}} [opts]
 */
export function runsOf(raw, { max = 140, sentence = false } = {}) {
  const refs = [];
  const src = cleaned(raw.replaceAll(NOTE_REF, ''), (id) => { refs.push(id); return NOTE_REF; });
  const spans = spansOf(src);
  const v = visibleOf(src);
  const math = [...src.matchAll(MATH)].filter((m) => !spans.some((s) => s.kind === 'code' && m.index >= s.a && m.index < s.b)).map((m) => ({ a: m.index, b: m.index + m[0].length, tex: m[1] }));
  const inMath = (at) => math.find((x) => at >= x.a && at < x.b);
  let stop = v.text.length;
  if (sentence) {
    const masked = [...v.text].length === v.text.length ? v.text.split('').map((c, i) => (inMath(v.map[i]) ? 'x' : c)).join('') : v.text;   // 수식 안의 점은 문장의 끝이 아니다
    stop = firstSentence(masked);
  }
  if (stop > max) {
    stop = max;
    const gap = v.text.lastIndexOf(' ', max);
    if (gap > max * 0.6) stop = gap;
    const cut = inMath(v.map[stop - 1]);
    if (cut) while (stop < v.map.length && v.map[stop] < cut.b) stop += 1;   // 수식은 자르지 않는다
    if (/[\ud800-\udbff]/.test(v.text[stop - 1])) stop -= 1;   // 두 칸짜리 글자(이모지)의 가운데
  }
  const runs = [];
  let style = null;
  for (let i = 0; i < stop; i++) {
    const at = v.map[i];
    const tex = inMath(at);
    if (tex) {
      if (runs.at(-1)?.tex !== tex.tex || runs.at(-1).at !== tex.a) runs.push({ tex: tex.tex, at: tex.a });
      style = null;
      continue;
    }
    if (v.text[i] === NOTE_REF) {
      runs.push({ note: refs.shift() });
      style = null;
      continue;
    }
    const on = {};
    for (const s of spans) if (at >= s.a && at < s.b) on[s.kind] = s.kind === 'mark' || s.kind === 'color' ? s.value || 'yellow' : true;
    const key = JSON.stringify(on);
    if (key !== style) runs.push({ s: '', ...on });
    style = key;
    runs.at(-1).s += v.text[i];
  }
  for (const r of runs) delete r.at;
  return { runs: runs.filter((r) => r.tex || r.s || r.note), more: !!v.text.slice(stop).replaceAll(NOTE_REF, '').trim() };
}

/**
 * 다시 그릴 때 가지를 알아보는 이름들 (문서 차례) — 위 가지의 이름과 자기 종류·글, 같은 것이 여럿이면 차례. 글을 고쳐도 다른 가지의 이름은 그대로다
 */
export function keysOf(root) {
  const out = [];
  const walk = (node, prefix) => {
    const seen = new Map();
    out[node.i] = prefix;
    for (const c of node.children) {
      const own = `${c.kind[0]}:${visibleText(c.caption || c.text || '').slice(0, 60)}`;
      const k = seen.get(own) ?? 0;
      seen.set(own, k + 1);
      walk(c, `${prefix}/${own}${k ? `#${k}` : ''}`);
    }
  };
  walk(root, '');
  return out;
}
