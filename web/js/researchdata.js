// 리서치 지도 (D219)의 계산 — 화면(research.js) 없이 돌아가는 것만: 거꾸로 연결, 연결된 것의 목록, 빈 곳, 요청 글에 넣을 경로, 마인드맵의 나무 (D225).
// DOM·store 를 쓰지 않는다 (tools/rules_check.mjs 가 Node 에서 tools/edges/research_cases.js 로 시험한다).
// 지도 하나는 GET /api/research 의 것 — {path, title, question, mtime, heads, links: [{line, text, path?, exists, dir, mtime, clips, outside}], gaps}.

/** 지도가 가리키는 프로젝트 안의 것 — 경로마다 한 번, 처음 나온 차례 (밖·숨김은 뺀다) */
export function linksOf(map) {
  const seen = new Set();
  const out = [];
  for (const l of map?.links || []) {
    if (l.outside || l.path == null || seen.has(l.path)) continue;
    seen.add(l.path);
    out.push(l);
  }
  return out;
}

/** 그 경로를 가리키는 지도들 — [{map, line}] (지도 자신은 빼고, 한 지도는 한 번 — 처음 가리킨 줄). 리서치는 문서를 소유하지 않는다: 여럿일 수 있다 */
export function backlinksOf(maps, path) {
  const out = [];
  for (const m of maps || []) {
    if (m.error || m.path === path) continue;
    const hit = (m.links || []).find((l) => !l.outside && l.path === path);
    if (hit) out.push({ map: m, line: hit.line });
  }
  return out;
}

/** 요청 글에 넣을 '@경로' 들 — 있는 것만, 지도에 나온 차례. 폴더도 (@폴더) */
export const atPaths = (map) => linksOf(map).filter((l) => l.exists).map((l) => `@${l.path}`);

/**
 * 지도의 빈 곳을 보일 차례로 — [{code, n?, line?}]. code: question·criteria·subq·links·missing·newer·unlinked·answer·noanswer·outside.
 * 틀을 강제하지 않는다: 하위 질문·답 절이 없으면 그 안의 것은 말하지 않고, 답 절이 없는 것은 '아직' 으로만 (noanswer).
 */
export function gapsOf(map) {
  const g = map?.gaps;
  if (!g) return [];
  const out = [];
  if (g.question) out.push({ code: 'question' });
  if (g.criteria) out.push({ code: 'criteria' });
  if (g.subq) out.push({ code: 'subq' });
  if (g.links) out.push({ code: 'links' });
  if (g.missing) out.push({ code: 'missing', n: g.missing });
  if (g.newer) out.push({ code: 'newer', n: g.newer });
  if (g.unlinked?.length) out.push({ code: 'unlinked', n: g.unlinked.length, line: g.unlinked[0] });
  if (g.answer === false) out.push({ code: 'answer' });
  if (g.answer == null) out.push({ code: 'noanswer' });
  if (g.outside) out.push({ code: 'outside', n: g.outside });
  return out;
}

/** 지도의 이름 — 제목, 없으면 파일 이름 */
export const mapName = (map) => map?.title || (map?.path || '').split('/').pop().replace(/\.(md|markdown)$/i, '');

// ---- 마인드맵 (D225) — 지도의 글을 그대로 나무로 ---------------------------------------------------

const MM_MAX = 400;          // 노드 수 — 넘으면 '…' 한 노드로 끝낸다
const MM_TEXT = 80;          // 노드 글의 길이
const FOLDED = /^(기록|log|record|history)(?![A-Za-z])/i;   // 처음에 접어 두는 절 — 리서치의 기록은 길어진다
const SUBQ = /하위\s?질문|sub[- ]?questions?/i;   // 하위 질문 절 (research.py 의 SUBQ 와 같은 낱말) — 마인드맵이 좁으면 이 절만 펼쳐 둔다
const HEAD_RE = /^(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$/;
const ITEM_RE = /^([ \t]*)(?:[-*+]|\d{1,9}[.)])[ \t]+(.*)$/;
const FENCE_RE = /^[ \t]*(`{3,}|~{3,})/;
const LINK_RE = /(!?)\[([^\]]*)\]\(([^)\s]*)(?:\s+"[^"]*")?\)|<((?:[^<>\s:]+\/)*[^<>\s:]+\.[A-Za-z0-9]+)>/g;

const width = (s) => s.replace(/\t/g, '    ').length;

/** 글의 꾸밈을 걷는다 — 굵게·기울임·취소선·코드·HTML 태그·각주 표시 */
const plain = (s) => s.replace(/<[^>]+>/g, '').replace(/\[\^[^\]]+\]/g, '').replace(/(\*\*|__|~~|`)/g, '').replace(/(^|[\s(])[*_]([^*_\s][^*_]*)[*_](?=[\s).,]|$)/g, '$1$2');

/**
 * 한 줄의 글 → 조각들 [{text} | {text, path, exists, line}]. 링크는 지도가 읽은 연결(map.links — 같은 줄·같은 글)과 맞춘다:
 * 프로젝트 안의 것만 연결이고, 인터넷·밖·앵커만인 링크는 글로 남긴다. 그림은 뺀다
 */
function partsOf(text, line, links, used) {
  const parts = [];
  let at = 0;
  let len = 0;
  const push = (piece) => {
    if (len >= MM_TEXT) return;
    const room = MM_TEXT - len;
    const cut = piece.text.length > room ? { ...piece, text: `${piece.text.slice(0, room - 1)}…` } : piece;
    len += cut.text.length;
    const last = parts[parts.length - 1];
    if (!cut.path && last && !last.path) last.text += cut.text;
    else parts.push(cut);
  };
  for (const m of text.matchAll(LINK_RE)) {
    if (m.index > at) push({ text: plain(text.slice(at, m.index)) });
    at = m.index + m[0].length;
    if (m[1]) continue;   // 그림
    const label = (m[2] ?? m[4] ?? '').trim();
    const shown = plain(label) || label;
    const hit = links.find((l) => l.line === line && l.text === label && !used.has(l) && !l.outside && l.path != null);
    if (hit) {
      used.add(hit);
      push({ text: shown || hit.path, path: hit.path, exists: !!hit.exists, line });
    } else if (shown) push({ text: shown });
  }
  if (at < text.length) push({ text: plain(text.slice(at)) });
  for (const p of parts) if (!p.path) p.text = p.text.replace(/\s+/g, ' ');
  if (parts[0] && !parts[0].path) parts[0].text = parts[0].text.replace(/^\s+/, '');
  const last = parts[parts.length - 1];
  if (last && !last.path) last.text = last.text.replace(/\s+$/, '');
  return parts.filter((p) => p.path || p.text);
}

/**
 * 지도의 마인드맵 나무 (D225). 가운데는 질문(없으면 제목·파일 이름), 가지는 절 제목(## 아래)과 목록 항목(들여쓰기대로) — 지도의 글에서 바로 짓는다
 * (따로 적는 그림이 아니라 어긋나지 않는다). 표·코드 블록(그림·차트도)·인용은 넣지 않고, 절 안의 문단은 첫 줄만 한 노드로 (# 제목 아래 머리말은 빼고).
 * 하위 질문의 연결 없는 항목(빈 곳 unlinked)은 gap 'unlinked', 아무것도 없는 절은 gap 'empty'. 기록 절은 접어 둔다.
 * lines: 원문의 줄 (머리 설정 포함 — 줄 번호가 지도의 것과 같게). 노드: {line, kind: root|head|item|text, parts, gap?, fold?, sub?(하위 질문 절), children}
 */
export function mapTree(map, lines) {
  const links = map?.links || [];
  const used = new Set();
  const unlinked = new Set(map?.gaps?.unlinked || []);
  const rootText = (map?.question || map?.title || mapName(map) || '').trim();
  const root = { line: 1, kind: 'root', parts: [{ text: rootText.length > MM_TEXT ? `${rootText.slice(0, MM_TEXT - 1)}…` : rootText }], children: [] };
  let count = 1;
  let start = 0;
  if ((lines[0] || '').trim() === '---') {
    for (let i = 1; i < Math.min(lines.length, 300); i += 1) {
      if (/^(---|\.\.\.)\s*$/.test(lines[i])) {
        start = i + 1;
        break;
      }
    }
  }
  const heads = [{ level: 1, node: root }];   // 절 제목의 쌓임 — 맨 아래는 가운데
  let items = [];                              // 지금 절의 목록 항목 쌓임 [{indent, node}]
  let fence = '';
  let para = false;                            // 문단 안 — 첫 줄만 노드로
  let full = false;
  const add = (parent, node) => {
    if (full) return null;
    if (count >= MM_MAX) {
      parent.children.push({ line: node.line, kind: 'text', parts: [{ text: '…' }], children: [] });
      full = true;
      return null;
    }
    count += 1;
    parent.children.push(node);
    if (parent.kind === 'head') parent.filled = true;
    return node;
  };
  for (let i = start; i < lines.length && !full; i += 1) {
    const raw = lines[i];
    const n = i + 1;
    const f = FENCE_RE.exec(raw);
    if (f) {
      const at = heads[heads.length - 1].node;
      if (at.kind === 'head') at.filled = true;   // 그림·코드도 절의 내용
      if (!fence) fence = f[1][0];
      else if (f[1][0] === fence) fence = '';
      items = [];
      para = false;
      continue;
    }
    if (fence) continue;
    if (!raw.trim()) {
      para = false;
      continue;
    }
    const h = HEAD_RE.exec(raw);
    if (h) {
      const level = h[1].length;
      items = [];
      para = false;
      if (level === 1) continue;   // 제목 — 가운데가 질문이나 제목이다
      while (heads.length > 1 && heads[heads.length - 1].level >= level) heads.pop();
      const parent = heads[heads.length - 1].node;
      const node = add(parent, { line: n, kind: 'head', parts: partsOf(h[2], n, links, used), fold: FOLDED.test(plain(h[2]).trim()), children: [], ...(SUBQ.test(plain(h[2])) ? { sub: true } : {}) });
      if (node) heads.push({ level, node });
      continue;
    }
    const top = heads[heads.length - 1].node;
    if (top.kind === 'head') top.filled = true;
    const it = ITEM_RE.exec(raw);
    if (it) {
      para = false;
      const indent = width(it[1]);
      while (items.length && items[items.length - 1].indent >= indent) items.pop();
      const parent = items.length ? items[items.length - 1].node : heads[heads.length - 1].node;
      const text = it[2].replace(/^\[[ xX]\]\s+/, (box) => (box[1] === ' ' ? '☐ ' : '☑ '));
      const node = add(parent, { line: n, kind: 'item', parts: partsOf(text, n, links, used), children: [], ...(unlinked.has(n) ? { gap: 'unlinked' } : {}) });
      if (node) items.push({ indent, node });
      continue;
    }
    if (/^\s*(\||>|<!--)/.test(raw)) {   // 표·인용·주석
      para = false;
      continue;
    }
    if (items.length && width(/^[ \t]*/.exec(raw)[0]) > items[items.length - 1].indent) {   // 항목 아래 줄 — 그 항목의 연결만 (하위 질문의 아래 줄 링크도 그 항목의 것)
      const node = items[items.length - 1].node;
      for (const p of partsOf(raw.trim(), n, links, used)) if (p.path) node.parts.push({ text: ' ' }, p);
      continue;
    }
    items = [];
    if (para) continue;
    para = true;
    if (heads.length === 1) continue;   // # 제목 아래 머리말은 빼고
    const parts = partsOf(raw.trim(), n, links, used);
    if (parts.length) add(heads[heads.length - 1].node, { line: n, kind: 'text', parts, children: [] });
  }
  const mark = (node) => {
    if (node.kind === 'head' && !node.filled && !node.children.length) node.gap = 'empty';
    delete node.filled;
    node.children.forEach(mark);
  };
  mark(root);
  return root;
}
