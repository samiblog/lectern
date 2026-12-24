// 마인드맵에서 가지를 고치고 옮기고 더하고 지우는 계산 (D264) — DOM 을 쓰지 않는다. 문서는 줄 배열이고, 돌려주는 것도 줄 배열이다.
//
// - 가지는 원문의 줄이다: 절은 제목부터 다음 절 앞까지, 항목은 하위 항목까지, 표·그림은 캡션부터 자료 줄까지, 박스글은 여는 줄부터 닫는 줄까지.
// - 놓은 곳의 모양을 따른다: 절은 수준(#)을, 항목은 들여쓰기와 머리 글자(□ > ○ > - > ·, -, 1.)를 옆의 형제나 부모에 맞춘다.
// - 고친 글을 다시 읽어(docTree) 뜻한 나무와 같은지 본다. 다르면 {error: 'shape'} — 문서로 쓸 수 없는 모양이라는 뜻이고, 부르는 쪽은 아무것도 저장하지 않는다.
// - 결과는 {lines, line(그 가지의 줄), at(새 나무에서의 번호), map(옛 번호 → 새 번호)} 또는 {error}. 제목·캡션의 번호는 저장하는 길(lineedit.js 의 commit)이 맞춘다.

import { docTree } from './doctree.js';
import { headLevel, headsOf, sectionSpan, textboxesIn } from './docops.js';
import { bodyEnd, deckOf, frontEnd, indentLines, isBlank, itemOf, itemSpan, renumberFrom } from './lineops.js';
import { RANKS, markOf, markText } from './marklist.js';

const GLYPHS = ['□', '○', '-', '·'];
const HEAD_LINE = /^(\s{0,3}#{1,6}[ \t]+)(.*?)([ \t]+#+[ \t]*|[ \t]*)$/;
const COMMENT_LINE = /^\s*<!--(?!\s*\/?box\b).*-->\s*$/;

const NOTE_LINE = /^ {0,3}\[\^[^\]]+\]:/;

const isSection = (n) => n.kind === 'root' || n.kind === 'head';
const isMark = (n) => n.kind === 'item' && !!n.mark;
const rankOf = (n) => RANKS.findIndex((r) => r.includes(n.mark));
const leadOf = (s) => /^[ \t\u3000]*/.exec(s)[0];

/** 문서 → {root, nodes} — 번호(i)는 docmap.js 의 nodes 와 같은 문서 차례, up 은 부모 */
export function readTree(lines) {
  const root = docTree(lines, { name: '\u0000' });
  const nodes = [];
  const walk = (n, up) => {
    nodes.push(n);
    n.up = up;
    for (const c of n.children) walk(c, n);
  };
  walk(root, null);
  return { root, nodes };
}

const lastLine = (n) => n.children.reduce((m, c) => Math.max(m, lastLine(c)), n.b);

/** 가지가 차지하는 줄 [a, b] — 하위 가지까지, 끝의 빈 줄은 빼고. 바로 위에 붙은 주석 줄도 그 가지의 것이다. 밑줄로 만든 제목이면 null */
export function spanOf(lines, node) {
  let { a } = node;
  let b = lastLine(node);
  if (node.kind === 'head') {
    if (!headLevel(lines[a - 1])) return null;
    const end = sectionSpan(lines, a)[1];
    while (b < end && !NOTE_LINE.test(lines[b])) b += 1;   // 문서 끝에 모인 각주(와 그 뒤의 것)는 마지막 절의 것이 아니다
    while (b > a && isBlank(lines[b - 1])) b -= 1;
  } else if (node.kind === 'textbox') b = textboxesIn(lines).find((x) => x.a === a)?.end ?? b;
  else if (node.kind === 'item' && !node.mark) {
    const end = itemSpan(lines, a)?.[1] ?? b;
    while (b < end && !/^\s?<!--/.test(lines[b])) b += 1;   // 바로 아래에 붙여 쓴 주석(박스글의 닫는 줄)은 항목의 것이 아니다
    while (b > lastLine(node) && isBlank(lines[b - 1])) b -= 1;
  }
  if (node.kind !== 'item') while (a > 1 && COMMENT_LINE.test(lines[a - 2])) a -= 1;
  return [a, b];
}

// ---- 뜻한 나무와 견주기 -------------------------------------------------------------------------------

/** 견줄 이름 — 종류와 글만 (수준·번호·머리 글자는 옮기면 바뀐다) */
const sign = (n) => (n.kind === 'root' ? 'root' : `${n.kind}\u0001${n.caption ?? ''}\u0001${n.lead ?? ''}\u0001${n.text ?? ''}`);

/** 하위를 kidsOf 로 바꾼 나무를 문서 차례의 줄로 [{node, up(부모의 자리), size(하위까지의 수)}] */
function layout(root, kidsOf = (n) => n.children) {
  const list = [];
  const walk = (node, up) => {
    const at = list.length;
    const self = { node, up, size: 1 };
    list.push(self);
    for (const c of kidsOf(node)) walk(c, at);
    self.size = list.length - at;
  };
  walk(root, -1);
  return list;
}

/**
 * 고친 글을 다시 읽어 뜻한 나무(want — layout)와 견준다. 맞으면 새 가지들, 아니면 null.
 * 가지와 그 차례는 모두 같아야 하고, 고친 가지(at)는 부모와 하위까지 뜻한 대로여야 한다. 다른 가지의 묶음은 달라질 수 있다 — □ 하나가 작은 제목처럼 읽히는 규칙(doctree.js) 때문에
 * 둘레의 글이 □ 의 하위가 되거나 풀린다 (글은 그대로다). loose: 고친 가지의 글은 보지 않는다 (사람이 새로 쓴 글)
 */
function verified(lines, want, at = -1, { loose = false } = {}) {
  const got = layout(readTree(lines).root);
  if (got.length !== want.length) return null;
  const same = (x, y, i) => (loose && i === at ? x.node.kind === y.node.kind : sign(x.node) === sign(y.node));
  if (!got.every((x, i) => same(x, want[i], i))) return null;
  if (at >= 0) {
    const end = at + want[at].size;
    for (let i = at; i < end; i += 1) if (got[i].up !== want[i].up) return null;
    if (got[at].size !== want[at].size) return null;
  }
  return got.map((x) => x.node);
}

/** 옛 번호 → 새 번호 */
const mapOf = (want) => new Map(want.map((x, k) => /** @type {[number, number]} */ ([x.node.i, k])).filter(([i]) => i != null));

// ---- 줄을 걷고 넣기 ----------------------------------------------------------------------------------

const trimmed = (x) => {
  const out = x.slice();
  while (out.length && isBlank(out[0])) out.shift();
  while (out.length && isBlank(out.at(-1))) out.pop();
  return out;
};

/** 줄 a~b 를 걷는다 — 남은 빈 줄이 겹치지 않게 */
function cut(lines, a, b) {
  const before = lines.slice(0, a - 1);
  const after = lines.slice(b);
  if ((before.length && isBlank(before.at(-1))) || (after.length && isBlank(after[0]))) {
    while (before.length && isBlank(before.at(-1))) before.pop();
    while (after.length > 1 && isBlank(after[0]) && (isBlank(after[1]) || !before.length)) after.shift();
    if (before.length && after.length && !isBlank(after[0])) after.unshift('');
  }
  return [...before, ...after];
}

/** 줄 at(1부터) 앞에 block 을. above·below: 'tight'(빈 줄 없이) · 'blank'(빈 줄 하나) · 'keep'(뒤의 빈 줄을 있는 그대로) */
function place(lines, at, block, above, below) {
  const before = lines.slice(0, at - 1);
  const after = lines.slice(at - 1);
  if (above === 'blank' && before.length && !isBlank(before.at(-1))) before.push('');
  if (above === 'tight') while (before.length && isBlank(before.at(-1))) before.pop();
  if (below === 'blank' && after.length && !isBlank(after[0])) after.unshift('');
  if (below === 'tight') while (after.length && isBlank(after[0])) after.shift();
  const out = [...(before.every(isBlank) ? [] : before), ...block, ...after];
  if (isBlank(lines.at(-1) ?? 'x') && !isBlank(out.at(-1))) out.push('');   // 파일 끝의 줄바꿈은 그대로
  return out;
}

/** 형제 항목 prev·next 가 빈 줄을 사이에 두고 쓰였는지 — 하나뿐이면 그 목록의 첫 두 항목으로, 그것도 없으면 그 문서가 쓰는 대로 */
function isLoose(lines, prev, next) {
  let pair = prev && next ? [prev, next] : null;
  if (!pair) {
    const kids = (prev ?? next).up.children;
    const k = kids.findIndex((c, i) => c.kind === 'item' && kids[i + 1]?.kind === 'item');
    if (k < 0) return habit(lines, prev ?? next);
    pair = [kids[k], kids[k + 1]];
  }
  return isBlank(lines[spanOf(lines, pair[0])[1]] ?? 'x');
}

/** 그 문서가 같은 갈래의 항목(글머리 글자 · Markdown 목록) 사이를 띄우는지 — 많은 쪽. 글머리 글자는 항목과 그 하위 사이도 센다 */
function habit(lines, node) {
  let top = node;
  while (top.up) top = top.up;
  let loose = 0;
  let all = 0;
  const count = (line) => {
    all += 1;
    if (isBlank(lines[line] ?? 'x')) loose += 1;
  };
  const visit = (n) => n.children.forEach((c, k) => {
    if (c.kind === 'item' && isMark(c) === isMark(node)) {
      if (n.children[k + 1]?.kind === 'item') count((spanOf(lines, c) ?? [0, c.b])[1]);
      if (isMark(c) && c.children[0]?.kind === 'item') count(c.b);
    }
    visit(c);
  });
  visit(top);
  return loose * 2 > all;
}

/** 항목 parent 의 첫 하위를 띄워 쓸지 — Markdown 목록은 붙이고, 글머리 글자는 그 문서가 쓰는 대로 */
const firstGap = (lines, parent) => (isMark(parent) && habit(lines, parent) ? 'blank' : 'tight');

// ---- 놓을 곳의 모양으로 ---------------------------------------------------------------------------------

/** 절의 제목들을 level 부터로. 여섯 수준을 넘으면 null */
function relevel(block, level) {
  const heads = headsOf(block);
  const delta = level - heads[0].level;
  if (heads.some((h) => h.level + delta > 6 || h.level + delta < 1)) return null;
  const out = block.slice();
  for (const h of heads) out[h.n - 1] = out[h.n - 1].replace(/#{1,6}/, '#'.repeat(h.level + delta));
  return out;
}

/** 문서가 쓴 글머리 글자의 차례 — 안 쓴 것은 □ > ○ > - > · 에서 */
function glyphsOf(nodes) {
  const used = [...new Set(nodes.filter(isMark).map(rankOf).filter((r) => r >= 0))].sort();
  return { used, glyph: (r) => nodes.find((n) => isMark(n) && rankOf(n) === r)?.mark ?? GLYPHS[r] };
}

/** 글머리 글자 rank 의 한 수준 아래 — 문서가 쓴 차례에서. 없으면 바로 다음 글자 */
const under = (used, rank) => used.find((r) => r > rank) ?? rank + 1;

/** 항목과 하위가 모두 한 줄짜리 항목인지 (다른 목록으로 바꿔 쓸 수 있는지) */
const plainItems = (n) => n.kind === 'item' && !n.task && n.children.every(plainItems);

/** 항목의 표시를 뺀 글 (이어 쓴 줄은 한 줄로) */
function ownText(lines, node) {
  const e = textOf(lines, node);
  return e ? e.text.split('\n').map((s) => s.trim()).join(' ') : null;
}

/** 항목과 하위를 다른 목록의 모양으로 다시 쓴다 — head(수준) 이 줄의 앞부분을 준다. 바꿔 쓸 수 없으면 null */
function rewritten(lines, node, head) {
  if (!plainItems(node)) return null;
  const out = [];
  const step = (n, depth) => {
    const text = ownText(lines, n);
    const pre = head(depth);
    if (text == null || pre == null) return false;
    out.push(`${pre}${text}`);
    return n.children.every((c) => step(c, depth + 1));
  };
  return step(node, 0) ? out : null;
}

/** 글머리 글자 항목들(하위까지)의 줄을 rank 부터로 고쳐 쓴다 — 하위는 문서의 차례대로 한 수준씩. 넣을 수 없으면 null */
function remarked(lines, block, a, node, rank, { used, glyph }) {
  const own = rankOf(node);
  if (own < 0 || rank === own) return block;
  const out = block.slice();
  const step = (n, r) => {
    if (!isMark(n)) return true;   // □ 아래에 쓴 문단·표는 그대로
    if (rankOf(n) >= 0) {
      if (r > 3) return false;
      const k = n.a - a;
      out[k] = out[k].replace(n.mark, glyph(r));
    }
    return n.children.every((c) => step(c, under(used, r)));
  };
  return step(node, rank) ? out : null;
}

/** Markdown 목록 항목의 줄들을 들여쓰기 width·표시 marker 로 */
function relead(block, width, marker) {
  const it = itemOf(block[0]);
  const out = indentLines(block, 2, block.length, width - it.width + (marker.length - it.marker.length));
  out[0] = `${it.quote}${' '.repeat(width)}${marker}${it.gap}${it.task}${it.text}`;
  return out;
}

const markerOf = (it) => (it.ordered ? `${it.num}${it.delim}` : it.marker);
const firstMarker = (it) => (it.ordered ? `1${it.delim}` : it.marker);

/** 새 줄 line 이 든 번호 목록을 start 부터 */
const renumbered = (lines, line, start) => (start != null && itemOf(lines[line - 1] ?? '')?.ordered ? renumberFrom(lines, line, start).lines : lines);

/** kids 에서 node 와 이어진 번호 항목들의 첫 번호와 (node 가 아닌) 항목 하나 — 번호 목록이 아니면 null */
function numbersOf(lines, kids, node) {
  const it = node?.kind === 'item' && !node.mark ? itemOf(lines[node.a - 1]) : null;
  if (!it?.ordered) return null;
  let k = kids.indexOf(node);
  while (k > 0 && kids[k - 1].kind === 'item' && !kids[k - 1].mark && itemOf(lines[kids[k - 1].a - 1])?.ordered) k -= 1;
  const other = kids[k] !== node ? kids[k] : kids[k + 1]?.kind === 'item' && !kids[k + 1].mark ? kids[k + 1] : null;
  return { start: itemOf(lines[kids[k].a - 1]).num, other };
}

/** 고친 줄의 번호 목록들을 맞추고 마지막으로 다시 견준다. fixes: [[가지의 새 번호, 첫 번호]…] */
function done(lines, want, at, fixes, opts) {
  let nodes = verified(lines, want, at, opts);
  if (!nodes) return { error: 'shape' };
  let out = lines;
  for (const [i, start] of fixes) if (i != null && nodes[i]) out = renumbered(out, nodes[i].a, start);
  if (out !== lines) nodes = verified(out, want, at, opts);
  if (!nodes) return { error: 'shape' };
  return { lines: out, line: Math.max(1, nodes[Math.max(0, at)].a), at, map: mapOf(want) };
}

// ---- 옮기기 ------------------------------------------------------------------------------------------

/**
 * 가지 from 을 가지 to 의 앞(before)·뒤(after)로, 또는 하위의 끝(into)으로 옮긴다. from·to 는 readTree 의 번호. {error}:
 * root(문서 제목·각주는 옮기지 않는다) · inside(자기 하위로) · same(그 자리) · leaf(문단·표 아래로) · section(절을 항목 아래로) · order(절을 그 절의 글보다 앞으로, 글을 하위 절 뒤로) ·
 * split(문단·표를 목록 한가운데로) · kind(바꿔 쓸 수 없는 목록) · deep(더 깊은 수준이 없다) · underline(밑줄로 만든 제목) · shape(문서로 쓸 수 없는 모양) · deck
 */
export function moveNode(lines, from, to, where) {
  if (deckOf(lines)) return { error: 'deck' };
  const { root, nodes } = readTree(lines);
  const node = nodes[from];
  const target = nodes[to];
  if (!node || !target || node.kind === 'root' || node.kind === 'notes' || target.kind === 'notes') return { error: 'root' };
  for (let n = target; n; n = n.up) if (n === node) return { error: n === target ? 'same' : 'inside' };
  if (target.kind === 'root' && where !== 'into') return { error: 'root' };
  const parent = where === 'into' ? target : target.up;
  if (!isSection(parent) && !['item', 'textbox'].includes(parent.kind)) return { error: 'leaf' };
  const kids = parent.children;
  let index = where === 'into' ? kids.length : kids.indexOf(target) + (where === 'after' ? 1 : 0);
  if (where === 'into' && kids.at(-1)?.kind === 'notes') index -= 1;
  if (node.kind !== 'head') {   // 절의 자기 글은 하위 절보다 앞이다
    const firstHead = kids.findIndex((c) => c.kind === 'head');
    if (isSection(parent) && firstHead >= 0 && index > firstHead) {
      if (where !== 'into') return { error: 'order' };
      index = firstHead;
    }
  } else if (!isSection(parent)) return { error: 'section' };
  else if (index <= kids.findLastIndex((c) => c.kind !== 'head' && c.kind !== 'notes')) return { error: 'order' };
  const was = kids.indexOf(node);
  if (was >= 0 && (index === was || index === was + 1)) return { error: 'same' };
  const span = spanOf(lines, node);
  const next = kids[index] ?? null;
  const prev = kids.slice(0, index).findLast((c) => c !== node) ?? null;
  if (!span || (next && !spanOf(lines, next)) || (prev && !spanOf(lines, prev)) || (node.kind === 'head' && parent.kind === 'head' && !spanOf(lines, parent))) return { error: 'underline' };

  // 넣을 자리 — 옮기기 전의 줄로. 그 줄 앞에 넣는다
  const spot = next && next.kind !== 'notes' ? spanOf(lines, next)[0] : prev ? spanOf(lines, prev)[1] + 1
    : node.kind === 'head' ? (parent.kind === 'root' ? bodyEnd(lines) : spanOf(lines, parent)[1]) + 1 : (parent.a ? parent.b : frontEnd(lines)) + 1;

  let block = trimmed(lines.slice(span[0] - 1, span[1]));
  const near = [prev, next].find((c) => c?.kind === 'item') ?? null;
  let above = 'blank';
  let below = 'blank';
  if (node.kind === 'head') {
    const sib = prev?.kind === 'head' ? prev : next?.kind === 'head' ? next : null;
    block = relevel(block, sib ? sib.level : parent.kind === 'root' ? 2 : parent.level + 1);
    if (!block) return { error: 'deep' };
  } else if (node.kind === 'item') {
    const like = near ?? (parent.kind === 'item' ? parent : null);
    const marks = like ? isMark(like) : isMark(node);
    if (marks) {
      const glyphs = glyphsOf(nodes);
      const rank = near ? rankOf(near) : parent.kind === 'item' ? under(glyphs.used, rankOf(parent)) : rankOf(node);
      if (like && (rank > 3 || rankOf(like) < 0)) return { error: 'deep' };
      const ranks = [rank];
      block = isMark(node) ? remarked(lines, block, span[0], node, rank, glyphs) : rewritten(lines, node, (depth) => {
        ranks[depth] ??= under(glyphs.used, ranks[depth - 1]);
        return ranks[depth] > 3 ? null : `${glyphs.glyph(ranks[depth])} `;
      });
      if (!block) return { error: isMark(node) || plainItems(node) ? 'deep' : 'kind' };
    } else {
      const it = near ? itemOf(lines[near.a - 1]) : parent.kind === 'item' ? itemOf(lines[parent.a - 1]) : null;
      const width = near ? it.width : it ? it.content : 0;
      if (isMark(node)) block = rewritten(lines, node, (depth) => `${' '.repeat(width + 2 * depth)}${near && !depth && !it.ordered ? it.marker : '-'} `);
      else block = relead(block, width, near ? markerOf(it) : firstMarker(itemOf(block[0])));
      if (!block) return { error: 'kind' };
      if (near && it.ordered && isMark(node)) block = relead(block, width, markerOf(it));
    }
    if (prev?.kind === 'item') above = isLoose(lines, prev, next?.kind === 'item' ? next : null) ? 'blank' : 'tight';
    else if (!prev && parent.kind === 'item') above = firstGap(lines, parent);
    if (next?.kind === 'item') below = isLoose(lines, prev?.kind === 'item' ? prev : null, next) ? 'blank' : 'tight';
    else if (!next && parent.kind === 'item') below = 'keep';
  } else {
    if (prev?.kind === 'item' && next?.kind === 'item') return { error: 'split' };
    const width = parent.kind === 'item' && !parent.mark ? itemOf(lines[parent.a - 1]).content : 0;
    const lead = leadOf(block.find((s) => !isBlank(s)) ?? '').length;
    if (width !== lead) block = block.map((s) => (s.trim() ? ' '.repeat(width) + s.slice(Math.min(lead, leadOf(s).length)) : s));   // 인용도 '>' 앞에서 들인다
  }

  const want = layout(root, (n) => {
    const out = [];
    n.children.forEach((c, k) => {
      if (n === parent && k === index) out.push(node);
      if (c !== node) out.push(c);
    });
    if (n === parent && index >= n.children.length) out.push(node);
    return out;
  });
  const at = want.findIndex((x) => x.node === node);
  const now = (n) => (n ? want.findIndex((x) => x.node === n) : null);
  const left = numbersOf(lines, node.up.children, node);   // 빠진 목록의 번호도
  const joined = near && near.up === parent ? numbersOf(lines, kids, near) : null;
  // 뒤에 넣을 것이면 먼저 넣고 걷는다 — 줄 번호가 밀리지 않게
  const out = spot > span[1] ? cut(place(lines, spot, block, above, below), span[0], span[1]) : place(cut(lines, span[0], span[1]), spot, block, above, below);
  return done(out, want, at, [[joined ? at : null, joined?.start], [now(left?.other), left?.start]]);
}

/**
 * 가지를 한 칸 옮긴다. dir: up·down(형제 사이에서) · in(바로 앞 형제의 하위로) · out(부모의 바로 뒤로). {error} 에 edge(더 갈 곳이 없다) · first(앞에 형제가 없다) · top(가장 바깥이다) · level(항목과 절만)
 */
export function shiftNode(lines, i, dir) {
  const { nodes } = readTree(lines);
  const node = nodes[i];
  if (!node || node.kind === 'root' || node.kind === 'notes') return { error: 'root' };
  const kids = node.up.children;
  const at = kids.indexOf(node);
  const near = kids[at + (dir === 'down' ? 1 : -1)];
  if (dir === 'up' || dir === 'down') {
    if (!near || near.kind === 'notes' || (near.kind === 'head') !== (node.kind === 'head')) return { error: 'edge' };
    return moveNode(lines, i, near.i, dir === 'up' ? 'before' : 'after');
  }
  if (node.kind !== 'item' && node.kind !== 'head') return { error: 'level' };
  if (dir === 'in') return near?.kind === node.kind ? moveNode(lines, i, near.i, 'into') : { error: 'first' };
  if (node.up.kind !== node.kind) return { error: 'top' };
  return moveNode(lines, i, node.up.i, 'after');
}

// ---- 지우기 ------------------------------------------------------------------------------------------

/** 가지를 하위까지 지운다. {lines, line(지운 자리의 줄), at(고를 가지 — 다음 형제, 없으면 앞 형제, 없으면 부모), map, count(함께 지운 하위 가지 수)} */
export function removeNode(lines, i) {
  if (deckOf(lines)) return { error: 'deck' };
  const { root, nodes } = readTree(lines);
  const node = nodes[i];
  if (!node || node.kind === 'root' || node.kind === 'notes') return { error: 'root' };
  const span = spanOf(lines, node);
  if (!span) return { error: 'underline' };
  const kids = node.up.children;
  const k = kids.indexOf(node);
  const then = [kids[k + 1], kids[k - 1]].find((x) => x && x.kind !== 'notes') ?? node.up;
  const want = layout(root, (n) => n.children.filter((c) => c !== node));
  const left = numbersOf(lines, kids, node);
  const r = done(cut(lines, span[0], span[1]), want, -1, [[left?.other ? want.findIndex((x) => x.node === left.other) : null, left?.start]]);
  if (r.error) return r;
  const at = want.findIndex((x) => x.node === then);
  return { ...r, at, line: Math.max(1, readTree(r.lines).nodes[at].a), count: layout(node).length - 1 };
}

// ---- 글 고치기와 더하기 --------------------------------------------------------------------------------

/**
 * 마인드맵에서 고칠 수 있는 가지의 글 {text(원문의 표시 그대로, 이어 쓴 줄은 \n), heads(줄마다의 앞부분), tail} — 제목·항목·문단만.
 * 밑줄로 만든 제목, 머리 글자를 굵게 감싼 항목, 표·차트·강조글 등은 null (글에서 고친다). 제목 없는 문서의 가운데(파일 이름)는 빈 글 — 고치면 제목이 생긴다
 */
export function textOf(lines, node) {
  if (node.kind === 'root' && !node.a) return node.children.some((c) => c.kind === 'head' && c.level === 1) ? null : { text: '', heads: ['# '], tail: '' };
  const own = lines.slice(node.a - 1, node.b);
  if (!node.a || !own.length) return null;
  if (node.kind === 'root' || node.kind === 'head') {
    const m = own.length === 1 && HEAD_LINE.exec(own[0]);
    return m ? { text: m[2], heads: [m[1]], tail: m[3] } : null;
  }
  if (node.kind !== 'item' && node.kind !== 'para') return null;
  let head = leadOf(own[0]);
  if (isMark(node)) {
    const mark = markOf(markText(own[0].trim()));
    if (!mark || !own[0].slice(head.length).startsWith(mark.prefix)) return null;
    head += mark.prefix;
  } else if (node.kind === 'item') {
    const it = itemOf(own[0]);
    if (!it) return null;
    head = `${it.quote}${it.lead}${it.marker}${it.gap || ' '}${it.task}`;
  }
  const heads = [head, ...own.slice(1).map(leadOf)];
  return { text: own.map((s, k) => s.slice(heads[k].length)).join('\n'), heads, tail: '' };
}

/** 가지 i 의 글을 text 로. {error}: root(고칠 수 없는 가지) · empty · shape */
export function setText(lines, i, text) {
  const { root, nodes } = readTree(lines);
  const node = nodes[i];
  const e = node && !deckOf(lines) ? textOf(lines, node) : null;
  if (!e) return { error: 'root' };
  const rows = text.split('\n').map((s) => s.replace(/\s+$/, '')).filter((s) => s.trim());
  if (!rows.length) return { error: 'empty' };
  if (!node.a) {   // 제목 없는 문서에 제목을
    const at = frontEnd(lines);
    const rest = lines.slice(at);
    while (rest.length && isBlank(rest[0])) rest.shift();
    return done([...lines.slice(0, at), ...(at ? [''] : []), `# ${rows.join(' ').trim()}`, '', ...rest], layout(root), i, [], { loose: true });
  }
  const own = rows.map((s, k) => `${e.heads[k] ?? e.heads.at(-1)}${s.trimStart()}${k ? '' : e.tail}`);
  return done([...lines.slice(0, node.a - 1), ...own, ...lines.slice(node.b)], layout(root), i, [], { loose: true });
}

/**
 * 가지 i 의 앞(before)·뒤(after)에 형제를, 또는 하위의 끝(into)에 새 가지를 더한다 — 절 옆이면 절, 하위 절만 있는 절의 아래면 절, 그 밖에는 항목.
 * 새 가지가 무엇이 되는지는 kindOfNew 가 말한다. {lines, line, at, map} 또는 {error}
 */
export function addNode(lines, i, where, text) {
  if (deckOf(lines)) return { error: 'deck' };
  const { root, nodes } = readTree(lines);
  const plan = newAt(nodes, i, where);
  if (plan.error) return plan;
  const { parent, index, kind } = plan;
  const words = text.replace(/\s*\n\s*/g, ' ').trim();
  if (!words) return { error: 'empty' };
  const kids = parent.children;
  const prev = kids[index - 1] ?? null;
  const next = kids[index]?.kind === 'notes' ? null : kids[index] ?? null;
  if ((prev && !spanOf(lines, prev)) || (next && !spanOf(lines, next)) || (kind === 'head' && parent.kind === 'head' && !spanOf(lines, parent))) return { error: 'underline' };
  const near = kind !== 'item' ? null : [where === 'before' ? next : prev, prev, next].find((c) => c?.kind === 'item') ?? null;
  let row;
  if (kind === 'head') {
    const sib = [prev, next].find((c) => c?.kind === 'head');
    const level = sib ? sib.level : parent.kind === 'root' ? 2 : parent.level + 1;
    if (level > 6) return { error: 'deep' };
    row = `${'#'.repeat(level)} ${words}`;
  } else if (near ? isMark(near) : isMark(parent)) {
    const { used, glyph } = glyphsOf(nodes);
    const rank = near ? rankOf(near) : under(used, rankOf(parent));
    if (rank > 3 || rank < 0) return { error: 'deep' };
    row = `${leadOf(lines[(near ?? parent).a - 1])}${glyph(rank)} ${words}`;
  } else {
    const it = near ? itemOf(lines[near.a - 1]) : parent.kind === 'item' ? itemOf(lines[parent.a - 1]) : null;
    row = near ? `${it.quote}${' '.repeat(it.width)}${markerOf(it)} ${it.task ? '[ ] ' : ''}${words}` : `${it?.quote ?? ''}${' '.repeat(it ? it.content : 0)}- ${words}`;
  }
  const spot = next ? spanOf(lines, next)[0] : prev ? spanOf(lines, prev)[1] + 1
    : kind === 'head' ? (parent.kind === 'root' ? bodyEnd(lines) : spanOf(lines, parent)[1]) + 1 : (parent.a ? parent.b : frontEnd(lines)) + 1;
  const beside = (c) => (kind === 'item' && c?.kind === 'item' ? (isLoose(lines, prev?.kind === 'item' ? prev : null, next?.kind === 'item' ? next : null) ? 'blank' : 'tight') : null);
  const above = beside(prev) ?? (!prev && parent.kind === 'item' ? firstGap(lines, parent) : 'blank');
  const below = beside(next) ?? (!next && parent.kind === 'item' ? 'keep' : 'blank');
  const fresh = { kind, text: words, children: [] };
  const want = layout(root, (n) => (n === parent ? [...n.children.slice(0, index), fresh, ...n.children.slice(index)] : n.children));
  const at = want.findIndex((x) => x.node === fresh);
  return done(place(lines, spot, [row], above, below), want, at, [[at, near ? numbersOf(lines, kids, near)?.start : null]], { loose: true });
}

/** 새 가지의 자리 {parent, index, kind} 또는 {error} */
function newAt(nodes, i, where) {
  const node = nodes[i];
  if (!node || node.kind === 'notes' || (node.kind === 'root' && where !== 'into')) return { error: 'root' };
  const parent = where === 'into' ? node : node.up;
  if (!isSection(parent) && !['item', 'textbox'].includes(parent.kind)) return { error: 'leaf' };
  const kids = parent.children;
  const count = kids.at(-1)?.kind === 'notes' ? kids.length - 1 : kids.length;
  if (where !== 'into') return { parent, index: kids.indexOf(node) + (where === 'after' ? 1 : 0), kind: node.kind === 'head' ? 'head' : 'item' };
  const heads = kids.findIndex((c) => c.kind === 'head');
  if (heads === 0 || (parent.kind === 'root' && !count)) return { parent, index: count, kind: 'head' };   // 하위 절만 있는 절·빈 문서
  return { parent, index: heads > 0 ? heads : count, kind: 'item' };
}

/** 그 자리에 더하면 무엇이 되는지 — 'head'·'item', 더할 수 없으면 '' (메뉴의 이름) */
export function kindOfNew(lines, i, where) {
  const plan = newAt(readTree(lines).nodes, i, where);
  return plan.error ? '' : plan.kind;
}
