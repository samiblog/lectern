// 보고서로 보낸 표·차트의 출처 (S5) — DOM 없는 계산. 표 점검은 studio/tests/source_cases.js (tools/rules_check.mjs 가 Node 에서 돌린다).
//
// 결과를 문서로 보낼 때 표·차트마다 바로 아래에 자료 줄 하나를 단다:
//   자료: 소비.equion · eq_c · 고친 차례 4 <!-- equion path="분석/소비.equion" view="an diag eq_c" item=2 rev=4 sum=1f3a9c02-77ab01cd -->
// - 글은 사람이 읽는 출처라 마음대로 고쳐도 된다 ('자료: 한국은행, 저자 추정'). 잇는 것은 뒤의 주석이다 — 다른 뷰어와 결과물에서는 보이지 않는다.
// - path 는 프로젝트 맨 위 기준 (터미널에서 'equion 경로 보기명령' 으로 그대로 친다), view 는 다시 볼 명령, item 은 그 보기의 몇째 표·차트,
//   rev 는 보낼 때의 고친 차례(0 은 모름), sum 은 보낸 표·차트와 캡션의 지문.
// - 낡았는지는 지문으로 본다: 고친 차례만 달라지고 값이 같으면 낡은 것이 아니다. 문서의 것을 이미 지금 값으로 고쳐 두었어도 낡은 것이 아니다.

/** 캡션 — 코어 refs.js 의 CAPTION 과 같은 꼴 (표·그림만) */
const CAPTION = /^(\s*(?:\*\*)?[〈<]?)(표|그림|Table|Figure)([ \t]*)(\d{1,4})(?=\.(?!\d)|:|[〉>]|\*\*)/;   // i18n-ok (원문의 낱말)
/** 자료·주 줄 — 코어 lineops.js 의 SOURCE 와 같은 꼴 */
const NOTE = /^[\s※*·•\-]*[(\[]?\s*(?:자료|출처|원자료|원문|주|source|sources|data source|note)\s*[)\]]?\s*[:：]/i;   // i18n-ok
const FENCE = /^ {0,3}(`{3,}|~{3,})[ \t]*([\w-]*)/;
const CHART = /^(?:vega-lite|vega|echarts|plotly|dot|graphviz|mermaid)$/i;
const SEPARATOR = /^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$/;
const STYLE_LINE = /^\s*(?:\/\/|%%)/;   // 도해 스타일·색 조합의 표시 줄 (작성 안내 — 사람이 고른 것)
const MARK = /[ \t]*<!-- equion path="([^"]*)" view="([^"]*)" item=(\d{1,4}) rev=(\d{1,9}) sum=([0-9a-f]{8})-([0-9a-f]{8}) -->/;
const REVISION = /(고친 차례|revision) \d+/;   // i18n-ok

const LOOK = /^[ \t]*(?:>[ \t]?)*[ \t]*<!--[ \t]*(?:표|tables?)[ \t]*[:：][ \t]*(?:스타일|style)[ \t:：=].*-->[ \t]*$/i;   // i18n-ok (표 스타일 줄)
const blank = (s) => !(s || '').trim();
const cellsOf = (row) => row.trim().replace(/^\|/, '').replace(/(?<!\\)\|\s*$/, '').split(/(?<!\\)\|/).map((c) => c.trim());

/** 글의 지문 — 8자리 16진수 (FNV-1a). 우연히 같을 일을 막는 것이지 숨기는 것이 아니다 */
export function hashOf(text) {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i += 1) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h.toString(16).padStart(8, '0');
}

/** 캡션의 제목 ('표 2. 적합 통계' → '적합 통계'). 캡션이 아니면 null */
export function titleOf(line) {
  const m = CAPTION.exec(line || '');
  return m ? line.slice(m[0].length).replace(/^(?:\.|:|[〉>])?(?:\*\*)?[.:]?\s*/, '').replace(/\*\*\s*$/, '').trim() : null;
}

/**
 * 글의 표와 차트 — 줄은 0부터. {kind: 'table'|'chart', a, b: 몸체의 첫·끝 줄, caption: 캡션 줄(-1), notes: 바로 아래의 자료·주 줄들, end: 마지막 줄, title}
 * @param {string[]} lines
 */
export function exhibitsIn(lines) {
  /** @type {{kind: string, a: number, b: number, caption: number, notes: number[], end: number, title: string}[]} */
  const out = [];
  const add = (kind, a, b) => {
    let c = a - 1;
    const top = kind === 'table' && LOOK.test(lines[c] ?? '') ? c : a;   // 표 바로 위의 스타일 줄(D267)은 건너뛴다 — 캡션은 그 위에. 몸체(a)는 표부터라 다시 보내도 그 줄은 남는다
    if (top !== a) c -= 1;
    while (c >= 0 && top - c <= 2 && blank(lines[c])) c -= 1;
    const title = titleOf(lines[c]);
    const notes = [];
    for (let i = b + 1, gap = 0; i < lines.length && gap < 2; i += 1) {
      if (blank(lines[i])) gap += 1;
      else if (NOTE.test(lines[i])) { notes.push(i); gap = 0; } else break;
    }
    out.push({ kind, a, b, caption: title === null ? -1 : c, notes, end: notes.length ? notes[notes.length - 1] : b, title: title || '' });
  };
  for (let i = 0; i < lines.length; i += 1) {
    const f = FENCE.exec(lines[i]);
    if (f) {
      let j = i + 1;
      while (j < lines.length && !(lines[j].trim().startsWith(f[1]) && !lines[j].trim().replace(/^[`~]+/, ''))) j += 1;
      if (j < lines.length && CHART.test(f[2])) add('chart', i, j);
      i = j;
    } else if (/^\s{0,3}\|/.test(lines[i]) && SEPARATOR.test(lines[i + 1] || '') && (lines[i + 1] || '').includes('-')) {
      let j = i + 1;
      while (/^\s{0,3}\|/.test(lines[j + 1] || '')) j += 1;
      add('table', i, j);
      i = j;
    }
  }
  return out;
}

/** 표·차트의 지문 — 칸 사이의 빈칸·맞춤 줄(|---|)·차트의 표시 줄은 보지 않는다 (읽는 사람이 고르는 모양이다) */
export function sumOf(lines, ex) {
  const body = lines.slice(ex.a, ex.b + 1);
  return hashOf(ex.kind === 'table'
    ? body.filter((_, i) => i !== 1).map((r) => cellsOf(r).join('|')).join('\n')
    : body.slice(1, -1).filter((s) => !STYLE_LINE.test(s) && !blank(s)).map((s) => s.trim()).join('\n'));
}
export const capOf = (ex) => hashOf(ex.title);

// ---- 자료 줄의 주석 -----------------------------------------------------------------------

const enc = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/-(?=-)/g, '&#45;');   // 주석 안의 '--' 는 옛 뷰어가 주석의 끝으로 읽는다
const dec = (s) => s.replace(/&#45;/g, '-').replace(/&gt;/g, '>').replace(/&lt;/g, '<').replace(/&quot;/g, '"').replace(/&amp;/g, '&');

/** @param {{path: string, view: string, item: number, rev: number, sum: string, cap: string}} s */
export const markText = (s) => `<!-- equion path="${enc(s.path)}" view="${enc(s.view)}" item=${s.item} rev=${s.rev} sum=${s.sum}-${s.cap} -->`;

/** 줄 끝의 주석을 읽는다. 없거나 꼴이 다르면 null */
export function parseMark(line) {
  const m = MARK.exec(line || '');
  if (!m || !Number(m[3])) return null;
  return { path: dec(m[1]), view: dec(m[2]), item: Number(m[3]), rev: Number(m[4]), sum: m[5], cap: m[6] };
}

/** 문서에 이어진 출처가 있을 것 같은지 — 그리기 전에 빠르게 */
export const hasMarks = (lines) => lines.some((s) => s.includes('<!-- equion path='));

/** 터미널의 명령에서 'equion 파일' 을 뺀 보기 명령 — "equion '내 자료/소비.equion' show Y" → 'show Y'. 따옴표 없이 온 '거시 자료.equion' 도 (이름은 늘 .equion 으로 끝난다) */
export const bareView = (command) => String(command || '').replace(/^equion\s+(?:'[^']*'|"[^"]*"|.*?\.equion(?!\S)|\S+)\s*/i, '').trim();

/** 보기 명령에 나오는 이름 가운데 그 파일에 있는 것들 — 차례대로, 한 번씩 */
export function namesIn(view, known) {
  const words = (view.match(/'[^']*'|"[^"]*"|\S+/g) || []).slice(1).map((w) => w.replace(/^(['"])(.*)\1$/, '$2'));
  return [...new Set(words.filter((w) => known.has(w)))];
}

/**
 * 결과 글의 표·차트마다 자료 줄을 단다.
 * @param {string} md
 * @param {{text: string, path?: string, rev?: number, links?: ({view: string, item: number} | null)[]}} from text: 보이는 글, links: 표·차트마다 다시 볼 명령(linksOf) — 없으면 글만
 * @param {number} [only] 하나만 (0부터) — 캡션부터 자료 줄까지만 돌려준다
 */
export function withSources(md, from, only = -1) {
  const lines = md.replace(/\r\n?/g, '\n').split('\n');
  const list = exhibitsIn(lines);
  const pieces = [];
  let at = 0;
  list.forEach((ex, i) => {
    const link = from.links?.[i];
    const mark = link ? ` ${markText({ path: from.path, ...link, rev: from.rev || 0, sum: sumOf(lines, ex), cap: capOf(ex) })}` : '';
    const row = [...(ex.notes.length ? [] : ['']), from.text + mark];
    if (i === only) pieces.push([...lines.slice(ex.caption < 0 ? ex.a : ex.caption, ex.end + 1), ...row]);
    else if (only < 0) pieces.push([...lines.slice(at, ex.end + 1), ...row, ...(blank(lines[ex.end + 1]) ? [] : [''])]);
    at = ex.end + 1;
  });
  if (only < 0) pieces.push(lines.slice(at));
  return pieces.flat().join('\n').trim();
}

const headOf = (lines, ex) => (ex.kind === 'table' ? cellsOf(lines[ex.a]) : null);
const alike = (a, b) => !a || !b || 2 * a.filter((x) => b.includes(x)).length >= Math.min(a.length, b.length);

/**
 * 이어진 표·차트가 지금 보기의 몇째인지 (0부터, 없으면 -1). 결과에 표가 하나 더 생기거나 없어지면 순번이 밀린다 — 순번만 믿으면 다른 표로 바꿔 끼운다.
 * 보낼 때의 제목(cap)이 같은 것을 먼저 찾고, 제목이 달라졌으면(표본 기간 등) 그 순번의 것이 머리행까지 비슷할 때만 그것으로 본다
 * @param {{item: number, kind: string, cap: string, head?: string[] | null}} src
 * @param {{lines: string[], list: any[]}} now
 */
export function placeOf(src, now) {
  const at = src.item - 1;
  const near = (x) => alike(src.head, headOf(now.lines, x));
  const named = now.list.flatMap((x, i) => (x.kind === src.kind && capOf(x) === src.cap && (x.title || near(x)) ? [i] : []));
  if (named.includes(at)) return at;
  if (named.length) return named.length === 1 ? named[0] : -1;   // 같은 제목이 여럿이고 순번도 밀렸다 — 짐작하지 않는다
  return now.list[at]?.kind === src.kind && near(now.list[at]) ? at : -1;
}

/**
 * 보이는 결과의 표·차트마다 같은 것이 나오는 보기 명령과 순번 — 없으면 null. 식을 막 추정한 결과처럼 파일을 고친 명령의 결과도 '보기'에 같은 표가 있으면 잇는다
 * @param {string} md
 * @param {{view: string, now: {lines: string[], list: any[]}}[]} looks 볼 만한 보기들 (앞의 것부터)
 * @param {boolean} [own] 첫 보기가 바로 이 결과의 명령이다 — 그사이 분석이 바뀌어 값이 달라도 그 순번에 잇는다 (바로 '낡음' 으로 보인다)
 */
export function linksOf(md, looks, own = false) {
  const lines = md.replace(/\r\n?/g, '\n').split('\n');
  return exhibitsIn(lines).map((ex, i) => {
    const sum = sumOf(lines, ex);
    for (const { view, now } of looks) {
      const same = (x) => !!x && x.kind === ex.kind && sumOf(now.lines, x) === sum && x.title === ex.title;
      const j = same(now.list[i]) ? i : now.list.findIndex(same);
      if (j >= 0) return { view, item: j + 1 };
    }
    const at = own && looks[0] ? placeOf({ item: i + 1, kind: ex.kind, cap: capOf(ex), head: headOf(lines, ex) }, looks[0].now) : -1;
    return at < 0 ? null : { view: looks[0].view, item: at + 1 };
  });
}

/**
 * 표에서 달라진 칸 — {cells: [{was, now, at: '행 · 열' 의 이름}], shape: 행·열이 달라졌는지}. 행이나 열이 늘고 줄었으면 이름(첫 칸·머리행)이 같은 것끼리 견준다.
 * 이름으로 짝지을 수 없거나 차트면 null
 */
export function cellsChanged(lines, src, now) {
  const next = now.list[placeOf(src, now)];
  if (src.kind !== 'table' || next?.kind !== 'table') return null;
  const rows = (ls, ex) => ls.slice(ex.a, ex.b + 1).filter((_, i) => i !== 1).map(cellsOf);
  const [was, is] = [rows(lines, src.ex), rows(now.lines, next)];
  const shape = was.length !== is.length || was.some((r, i) => r.length !== is[i].length);
  const place = (names, other) => (shape ? names.map((x) => other.indexOf(x)) : names.map((_, i) => i));
  const names = (t) => [t.map((r) => r[0]), t[0]];
  const [[rowsWas, colsWas], [rowsIs, colsIs]] = [names(was), names(is)];
  if (shape && [rowsWas, colsWas, rowsIs, colsIs].some((x) => new Set(x).size !== x.length)) return null;
  const [atRow, atCol] = [place(rowsWas, rowsIs), place(colsWas, colsIs)];
  const cells = was.flatMap((r, i) => r.flatMap((c, j) => {
    const to = is[atRow[i]]?.[atCol[j]];
    return to === undefined || to === c ? [] : [{ was: c, now: to, at: i ? [j && r[0], colsWas[j]].filter(Boolean).join(' · ') : '' }];
  }));
  return { cells, shape };
}

/** 문서에 이어진 표·차트들. line·from·to 는 1부터 (자료 줄 · 캡션이나 몸체의 첫 줄 · 끝 줄) */
export function sourcesIn(lines) {
  return exhibitsIn(lines).flatMap((ex) => {
    const i = ex.notes.find((n) => parseMark(lines[n]));
    return i === undefined ? [] : [{ ...parseMark(lines[i]), line: i + 1, from: (ex.caption < 0 ? ex.a : ex.caption) + 1, to: ex.end + 1,
      ex, kind: ex.kind, head: headOf(lines, ex), title: ex.title, docSum: sumOf(lines, ex), docCap: capOf(ex) }];
  });
}

/**
 * 달라진 칸에서 글 속에 남았을 수 있는 옛 값들 — [{was, now, cell: 그 칸의 옛 값 그대로}]. 소수는 둘째 자리까지 반올림한 것도 본다: 표의 0.9067 을 글에는 0.91 로 쓴다.
 * 반올림하면 새 값과 같아지는 것(글이 아직 맞는 것)과 너무 흔한 수(두 자리 못 되는 것, 세 자리 못 되는 정수)는 뺀다
 */
export function oldNumbers(cells) {
  const out = new Map();
  for (const { was, now } of cells) {
    const [a, b] = [was, now].map((s) => s.replace(/[,\s]/g, ''));
    if (!/^-?\d+(\.\d+)?$/.test(a) || !/^-?\d+(\.\d+)?(e[+-]?\d+)?$/i.test(b)) continue;
    const places = a.split('.')[1]?.length ?? 0;
    for (let d = places; d >= Math.min(places, 2); d -= 1) {
      const [r, n] = [Number(a).toFixed(d), Number(b).toFixed(d)];
      if (r !== n && r.replace(/[-.]/g, '').replace(/^0+/, '').length >= (d ? 2 : 3)) out.set(r, { now: n, cell: a });
    }
  }
  return [...out].map(([was, x]) => ({ was, ...x }));
}

const NUMBER = /(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?![\w]|\.\d)/g;

/** 글에 옛 값이 남은 줄 — [{line(1부터), was, now}]. 이어진 표·차트와 코드 안은 보지 않고, 이어진 표에 그 칸의 값이 도로 있으면(Ctrl+Z 로 되돌렸으면) 옛 값이 아니다 */
export function oldIn(lines, nums) {
  if (!nums.length) return [];
  const skip = new Set();
  const current = new Set();
  const tokens = (s) => (s.match(NUMBER) || []).map((x) => x.replace(/,/g, ''));
  for (const s of sourcesIn(lines)) for (let i = s.from - 1; i < s.to; i += 1) { skip.add(i); if (s.kind === 'table') tokens(lines[i]).forEach((x) => current.add(x)); }
  const map = new Map(nums.filter((x) => !current.has(x.cell)).map((x) => [x.was, x.now]));
  const out = [];
  let fence = '';
  lines.forEach((s, i) => {
    const f = FENCE.exec(s);
    if (f) { fence = !fence ? f[1] : s.trim().startsWith(fence) ? '' : fence; return; }
    if (fence || skip.has(i)) return;
    for (const x of new Set(tokens(s))) if (map.has(x)) out.push({ line: i + 1, was: x, now: map.get(x) });
  });
  return out;
}

/** 줄에 남은 옛 값을 지금 값으로 — 천 단위 쉼표는 글에 있던 대로 */
export function swapOld(line, was, now) {
  return line.replace(NUMBER, (x) => (x.replace(/,/g, '') !== was ? x : x.includes(',') ? now.replace(/^-?\d+/, (i) => i.replace(/\B(?=(\d{3})+$)/g, ',')) : now));
}

/**
 * 결과를 넣을 자리(at 줄 앞, 0부터)에서 결과의 제목이 될 단계 — 그 절보다 한 단계 아래. 앞서 보낸 결과의 작은 절 안이면 그 결과와 나란히
 * (보낸 것 다음에 또 보낼 때마다 한 단계씩 깊어지지 않게)
 */
export function levelAt(lines, at) {
  let fence = '';
  let head = -1;
  let level = 1;
  for (let i = 0; i < Math.min(at, lines.length); i += 1) {
    const f = FENCE.exec(lines[i]);
    if (f) fence = !fence ? f[1] : lines[i].trim().startsWith(fence) ? '' : fence;
    else if (!fence && /^#{1,6}\s/.test(lines[i])) { head = i; level = lines[i].match(/^#+/)[0].length; }
  }
  const sent = level > 2 && sourcesIn(lines).some((s) => s.from - 1 > head && s.from - 1 < at);
  return sent ? level - 1 : Math.min(6, level + 1);
}

/**
 * 끌어다 놓을 수 있는 자리 (S13) — 블록과 블록 사이. 머리 설정과 문서 제목 위, 표·차트와 그 캡션·자료 줄 사이는 뺀다
 * @param {string[]} lines
 * @param {{a: number, b: number, top: number, bottom: number, left: number, width: number}[]} blocks 화면의 블록 — 줄은 1부터, 위에서 아래로
 * @returns {{at: number, y: number, left: number, width: number}[]} at: 이 줄 앞에 (0부터)
 */
export function dropGaps(lines, blocks) {
  const kept = exhibitsIn(lines).map((x) => [x.caption < 0 ? x.a : x.caption, x.end]);
  const out = [];
  blocks.forEach((x, i) => {
    const next = blocks[i + 1];
    if (!i && !/^#\s/.test(lines[x.a - 1] || '')) out.push({ at: x.a - 1, y: x.top - 4, left: x.left, width: x.width });
    let at = Math.min(x.b, lines.length);
    while (at > x.a && blank(lines[at - 1])) at -= 1;   // 목록의 줄 범위는 뒤의 빈 줄까지일 수 있다
    out.push({ at, y: next && next.top > x.bottom ? (x.bottom + next.top) / 2 : x.bottom + 4, left: x.left, width: x.width });
  });
  return out.filter((g) => !kept.some(([from, to]) => from < g.at && g.at <= to));
}

/** 보낸 뒤 문서에서 손으로 고쳤는지 (표의 값이나 차트) */
export const edited = (src) => src.docSum !== src.sum;

/**
 * 지금 보기와 견준다: 'ok' · 'changed'(값이 바뀜 — 다시 보내기) · 'stale'(분석의 결과 자체가 낡음 — 다시 계산) · 'gone'(그 보기에 그 표가 없음)
 * @param {any} src sourcesIn 의 하나
 * @param {{lines: string[], list: any[], stale?: boolean}} now 지금 보기의 글과 표·차트
 */
export function judge(src, now) {
  const ex = now.list[placeOf(src, now)];
  if (!ex) return 'gone';
  const sum = sumOf(now.lines, ex);
  const cap = capOf(ex);
  if (sum !== src.sum && sum !== src.docSum) return 'changed';
  if (cap !== src.cap && src.docCap === src.cap) return 'changed';   // 캡션에 든 표본 기간 등 — 사람이 고쳐 쓴 캡션은 견주지 않는다
  return now.stale ? 'stale' : 'ok';
}

/** 표·차트 하나를 지금 값으로 바꾼 줄들 (캡션이나 몸체의 첫 줄부터 끝 줄까지). 사람이 고친 캡션·자료 글·열 맞춤·차트의 표시 줄은 둔다 */
export function renew(lines, src, now, rev) {
  const { ex } = src;
  const place = placeOf(src, now);
  const next = now.list[place];
  const fresh = now.lines.slice(next.a, next.b + 1);
  const old = lines.slice(ex.a, ex.b + 1);
  let body = fresh;
  if (ex.kind === 'table') {
    if (cellsOf(old[1]).length === cellsOf(fresh[1]).length) body = [fresh[0], old[1], ...fresh.slice(2)];
  } else {
    const same = FENCE.exec(old[0])?.[2] === FENCE.exec(fresh[0])?.[2];
    body = [same ? old[0] : fresh[0], ...(same ? old.slice(1, -1).filter((s) => STYLE_LINE.test(s)) : []), ...fresh.slice(1, -1), same ? old[old.length - 1] : fresh[fresh.length - 1]];
  }
  const out = [];
  for (let i = src.from - 1; i <= src.to - 1; i += 1) {
    if (i === ex.a) { out.push(...body); i = ex.b; continue; }
    let s = lines[i];
    if (i === ex.caption && src.docCap === src.cap && next.title && src.title) {
      const at = s.lastIndexOf(src.title);
      s = s.slice(0, at) + next.title + s.slice(at + src.title.length);
    } else if (i === src.line - 1) {
      s = s.replace(MARK, () => ` ${markText({ path: src.path, view: src.view, item: place + 1, rev, sum: sumOf(now.lines, next), cap: capOf(next) })}`).replace(REVISION, (_, w) => `${w} ${rev}`);
    }
    out.push(s);
  }
  return out;
}

/** 잇는 주석만 뗀 줄 — 자료 글은 남는다 */
export const unlink = (line) => line.replace(MARK, '');

/**
 * 여럿을 한 번에 — 처음부터 끝까지의 줄 범위 하나로 (저장 한 번, 되돌리기 한 걸음). start 는 1부터
 * @param {string[]} lines
 * @param {{src: any, now: any, rev: number}[]} picks
 */
export function renewAll(lines, picks) {
  const list = [...picks].sort((x, y) => x.src.from - y.src.from);
  const start = list[0].src.from;
  const end = Math.max(...list.map((p) => p.src.to));
  const after = [];
  let at = start;
  for (const p of list) {
    after.push(...lines.slice(at - 1, p.src.from - 1), ...renew(lines, p.src, p.now, p.rev));
    at = p.src.to + 1;
  }
  return { start, before: lines.slice(start - 1, end), after };
}

/** 문서에 적힌 경로가 가리키는 작업 파일 — 그대로, 아니면 끝이 같은 것 하나 (폴더를 옮겼거나 프로젝트를 다른 폴더에서 열었을 때), 아니면 이름이 같은 것 하나 */
export function findFile(path, files) {
  if (files.includes(path)) return path;
  const name = path.split('/').pop();
  const tail = files.filter((f) => f.endsWith(`/${path}`) || path.endsWith(`/${f}`));
  const same = files.filter((f) => f.split('/').pop() === name);
  return tail.length === 1 ? tail[0] : same.length === 1 ? same[0] : '';
}
