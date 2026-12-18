// 슬라이드의 원문 계산 (D96, DOM 없음): 칸 머리 줄·글자 크기 지시어를 읽고 고치고, 장을 더하고 복제하고 옮기고 지운다. 저장은 lineedit.js 가 한다.
// 줄 번호는 1부터. 장의 줄 범위 [a, b] 는 화면의 data-lines (slides.js 의 slideRule) — a 는 --- 다음 줄, b 는 다음 --- 앞 줄이다.
// 잘못된 요청은 {error: 까닭 이름} — 알림 문구는 부르는 쪽이 정한다.

/** 글자 크기를 정하는 구성 요소: 안쪽 이름 → 문서에 쓰는 한국어 낱말 (영어 낱말은 안쪽 이름 그대로) */
export const TEXT_WORDS = { title: '제목', sub: '소제목', body: '본문', table: '표', box: '강조글', code: '코드' };   // i18n-ok (문서의 문법)
/** 칸 배치: 이름 → [칸 자리(줄은 /), 열, 행]. t 는 제목 자리 */
export const LAYOUTS = {
  two: ['t t / a b', '1fr 1fr', 'auto 1fr'],
  'two-left': ['t t / a b', '2fr 1fr', 'auto 1fr'],
  'two-right': ['t t / a b', '1fr 2fr', 'auto 1fr'],
  three: ['t t t / a b c', '1fr 1fr 1fr', 'auto 1fr'],
  quad: ['t t / a b / c d', '1fr 1fr', 'auto 1fr 1fr'],
  'left-stack': ['t t / a b / a c', '3fr 2fr', 'auto 1fr 1fr'],
  'right-stack': ['t t / a b / c b', '2fr 3fr', 'auto 1fr 1fr'],
  kpi: ['t t t t / a b c d / e e e e', '1fr 1fr 1fr 1fr', 'auto auto 1fr'],
  'kpi-two': ['t t t / a b c / d d e', '1fr 1fr 1fr', 'auto auto 1fr'],
  stack: ['t / a / b', '1fr', 'auto 1fr 1fr'],
};

// 영어판이 쓰는 낱말 — 안쪽 이름과 같고, 강조글만 'callout' (박스글 Box 와 헷갈리지 않게. 예전 영어판이 쓴 'box' 도 읽는다)
export const TEXT_WORDS_EN = { title: 'title', sub: 'sub', body: 'body', table: 'table', box: 'callout', code: 'code' };
// '박스글' 은 강조글의 옛 이름이다 (D126) — 전에 쓴 슬라이드의 크기 줄을 그대로 읽는다
const KINDS = { ...Object.fromEntries(Object.entries(TEXT_WORDS).flatMap(([kind, word]) => [[kind, kind], [word, kind]])), callout: 'box', 박스글: 'box' };   // i18n-ok (문서의 문법)
const SIZE = /^\d{1,3}(?:\.\d)?$/;
// 격자·열·행 값 (style 속성에 들어간다). 13열 간트처럼 큰 격자도 쓴다 — 길이는 그것을 막지 않을 만큼만
export const SAFE_AREA = /^[\p{L}\p{N}_\s/.-]{1,4000}$/u;
export const SAFE_TRACK = /^[\w\s.,%()-]{1,600}$/;

/** text 값('표 14, 제목 30')들을 뒤의 것이 이기게 합친다 {table: 14, title: 30}. 모르는 낱말은 넘어간다 */
export function textSizes(...values) {
  const out = {};
  for (const value of values) {
    for (const part of typeof value === 'string' ? value.split(',') : []) {
      const m = /^\s*(\S+)\s+(\d{1,3}(?:\.\d)?)\s*$/.exec(part);
      if (m && Object.hasOwn(KINDS, m[1])) out[KINDS[m[1]]] = Number(m[2]);
    }
  }
  return out;
}

/** 칸 머리 줄을 낱말로: {name, words, size, at, odd(읽지 못한 것들)} */
function parseHead(head) {
  const [name = '', ...rest] = String(head).trim().split(/\s+/);
  const words = [];
  const odd = [];
  let size = null;
  let at = null;
  for (let i = 0; i < rest.length; i++) {
    const w = rest[i];
    if (w === 'at') {
      const box = rest.slice(i + 1, i + 5);
      if (box.length === 4 && box.every((x) => /^\d{1,4}$/.test(x))) {
        at = box.map(Number);
        i += 4;
      } else {   // 뒤의 수를 글자 크기로 읽지 않는다
        let n = i + 1;
        while (n < rest.length && /^-?\d/.test(rest[n])) n += 1;
        odd.push(rest.slice(i, n).join(' '));
        i = n - 1;
      }
    } else if (SIZE.test(w) && Number(w) > 0) size = Number(w);
    else if (/^[A-Za-z][\w-]*$/.test(w) && !w.startsWith('lec-')) words.push(w);
    else odd.push(w);
  }
  return { name, words, size, at, odd };
}

/** 칸 머리 줄의 ::: 뒤: 이름 다음에 꾸밈 낱말, 글자 크기(수), 자리(at x y 너비 높이). {name, words, size, at} */
export function readCellHead(head) {
  const { name, words, size, at } = parseHead(head);
  return { name, words, size, at };
}

/** 칸 머리 줄에서 읽지 못한 낱말들 (점검이 알린다 — slidelint.js) */
export const cellHeadOdds = (head) => parseHead(head).odd;

/** text 값에서 읽지 못한 부분들 */
export function textOdds(value) {
  return (typeof value === 'string' ? value.split(',') : []).map((x) => x.trim()).filter((part) => {
    const m = /^(\S+)\s+(\d{1,3}(?:\.\d)?)$/.exec(part);
    return part && !(m && Object.hasOwn(KINDS, m[1]));
  });
}

const RULE_LINE = /^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$/;

/** 줄마다 코드 블록 안(여닫는 줄 포함)인지 — 코드 속의 지시어·칸 표시는 코드다 */
function fencedLines(lines) {
  let open = '';
  return lines.map((s) => {
    const f = /^[ \t]*(`{3,}|~{3,})(.*)$/.exec(s);
    if (open) {
      if (f && f[1][0] === open[0] && f[1].length >= open.length && !f[2].trim()) open = '';
      return true;
    }
    if (f && !(f[1][0] === '`' && f[2].includes('`'))) open = f[1];
    return !!open;
  });
}

/** 장 a~b 에 지시어를 넣을 줄. 제목으로 갈리는 장(headingDivider)은 첫 줄이 제목이고 그 앞은 앞 장이라 제목 다음 줄에 */
function slideTop(lines, a, b) {
  let at = a;
  while (at <= b && (!lines[at - 1]?.trim() || RULE_LINE.test(lines[at - 1]))) at += 1;
  let before = at - 1;
  while (before > 0 && !lines[before - 1].trim()) before -= 1;
  return before > 0 && !RULE_LINE.test(lines[before - 1]) && /^#{1,6}\s/.test(lines[at - 1] ?? '') ? at + 1 : at;
}

/** 장(줄 a~b)의 지시어 <!-- text: 표 14 --> 에서 word 의 크기를 size 로 — 없으면 그 장 맨 앞에 넣는다. 바뀐 줄 배열 */
export function setTextSize(lines, a, b, word, size) {
  const next = lines.slice();
  const kind = KINDS[word];
  const fenced = fencedLines(lines);
  for (let n = a; n <= b; n++) {
    const m = fenced[n - 1] ? null : /^<!--\s*(_?text):\s*(.*?)\s*-->\s*$/.exec(lines[n - 1]);
    if (!m) continue;
    const parts = m[2].split(',').map((x) => x.trim()).filter((x) => x && KINDS[x.split(/\s+/)[0]] !== kind);
    next[n - 1] = `<!-- ${m[1]}: ${[...parts, `${word} ${size}`].join(', ')} -->`;
    return next;
  }
  const at = slideTop(lines, a, b);
  next.splice(at - 1, 0, `<!-- text: ${word} ${size} -->`, ...(lines[at - 1]?.trim() ? [''] : []));
  return next;
}

/** 칸 머리 줄(line)의 글자 크기를 size 로 — at 뒤의 수는 건드리지 않는다. 바뀐 줄 배열 */
export function setCellSize(lines, line, size) {
  const words = lines[line - 1].trim().split(/\s+/);
  const skip = words.indexOf('at');
  const i = words.findIndex((w, k) => k > 1 && SIZE.test(w) && !(skip >= 0 && k > skip && k <= skip + 4));
  if (i >= 0) words[i] = String(size);
  else words.push(String(size));
  const next = lines.slice();
  next[line - 1] = words.join(' ');
  return next;
}

const blank = (s) => !String(s ?? '').trim();

/** 범위의 앞뒤 빈 줄을 뺀 [a, b] */
function trimmed(lines, [a, b]) {
  let x = a;
  let y = b;
  while (x < y && blank(lines[x - 1])) x += 1;
  while (y > x && blank(lines[y - 1])) y -= 1;
  return [x, y];
}

const CELL_HEAD = /^:::\s+\S/;
const NOTE_LINE = /^\s*<!--.*-->\s*$/;

/**
 * 장 [a, b] 에 배치를 넣는다 — 사람이 키만으로 칸을 만드는 길 (D96). 배치 지시어를 쓰고(있던 배치·격자 지시어는 지운다),
 * 있는 칸은 차례대로 새 이름으로 바꾸고, 모자라는 칸은 뼈대로 더한다. 남는 칸은 그대로 둔다 (글을 지우지 않는다 — 점검에 나온다).
 * 칸이 없는 장의 글은 첫 칸에 넣는다. words: 뼈대의 글 {body, number, label}. {lines, line(첫 칸의 첫 줄)}
 */
export function setLayout(lines, span, name, words) {
  const names = [...new Set(LAYOUTS[name][0].split(/[\s/]+/))].filter((x) => x !== 't');
  const [start, end] = trimmed(lines, span);
  const top = slideTop(lines, start, end);   // 제목으로 갈리는 장이면 제목은 그 자리에 두고 다음 줄부터
  const fenced = fencedLines(lines);
  let cells = 0;
  const body = [];
  for (let n = top; n <= end; n++) {
    const s = lines[n - 1];
    if (fenced[n - 1] || !CELL_HEAD.test(s.trim())) {
      if (fenced[n - 1] || !/^<!--\s*_?(?:layout|grid|cols|rows):.*-->\s*$/.test(s)) body.push(s);
      continue;
    }
    const parts = s.trim().split(/\s+/);
    if (names[cells]) parts[1] = names[cells];
    cells += 1;
    body.push(parts.join(' '));
  }
  while (top > start && blank(body[0]) && body.length) body.shift();
  if (!cells) {
    const content = (s) => s.trim() && !NOTE_LINE.test(s) && !/^#{1,2}\s/.test(s);
    const first = body.findIndex(content);
    if (first >= 0) {
      const last = body.length - 1 - [...body].reverse().findIndex(content);
      body.splice(last + 1, 0, ':::');
      body.splice(first, 0, `::: ${names[0]}`);
      cells = 1;
    }
  }
  for (const [i, cell] of names.entries()) {
    if (i < cells) continue;
    const number = name.startsWith('kpi') && i < (name === 'kpi' ? 4 : 3);
    if (body.at(-1)?.trim()) body.push('');
    body.push(`::: ${cell} ${number ? 'kpi' : 'card'}`, ...(number ? [`**${words.number}**`, words.label] : [words.body]), ':::');
  }
  const out = [...(top > start ? [''] : []), `<!-- layout: ${name} -->`, '', ...body];
  const next = lines.slice();
  next.splice(top - 1, Math.max(0, end - top + 1), ...out);
  return { lines: next, line: top + out.findIndex((s) => CELL_HEAD.test(s)) + 1 };
}

const CELL_END = /^:::\s*$/;
const COMMENT_OPEN = /^\s*<!--/;
const SLIDE_SHAPE = /^<!--\s*_?(?:layout|grid|cols|rows|class|paginate|links):.*-->\s*$/;   // links: 칸 사이 화살표는 칸 이름을 따르니 템플릿의 것으로 (D247)

/** 템플릿 글을 줄로. {{제목}} 을 title 로 바꾸고 앞뒤 빈 줄을 뗀다 */
export function templateLines(text, title) {
  const lines = String(text).replace(/\{\{(제목|title)\}\}/g, title).split('\n');   // i18n-ok (템플릿의 문법)
  while (lines.length && blank(lines[0])) lines.shift();
  while (lines.length && blank(lines.at(-1))) lines.pop();
  return lines;
}

/** 고칠 첫 줄: 지시어·빈 줄이 아닌 첫 줄 (0부터) */
const firstText = (lines) => Math.max(0, lines.findIndex((s) => s.trim() && !COMMENT_OPEN.test(s)));

/** 장 [a, b] 뒤에 템플릿으로 새 장을 넣는다. {lines, line(고칠 첫 줄)} */
export function addTemplate(lines, span, template) {
  const [, end] = trimmed(lines, span);
  const next = lines.slice();
  next.splice(end, 0, '', '---', '', ...template);
  return { lines: next, line: end + 4 + firstText(template) };
}

/** 장 [a, b] 앞에 템플릿으로 새 장을 넣는다 — 맨 앞 장 앞에도 (D247). 장 앞의 --- 와 빈 줄은 그대로 두고 그 뒤에. {lines, line(고칠 첫 줄)} */
export function addTemplateBefore(lines, span, template) {
  const [a, b] = span;
  let top = a;
  while (top <= b && (blank(lines[top - 1]) || RULE_LINE.test(lines[top - 1]))) top += 1;
  const next = lines.slice();
  next.splice(top - 1, 0, ...template, '', '---', '');
  return { lines: next, line: top + firstText(template) };
}

const CLASS_LINE = /^\s*<!--\s*_class\s*:\s*(.*?)\s*-->\s*$/;
export const SLIDE_LOOKS = ['lead', 'invert'];

/**
 * 장 모양 (D247): 장 구분(lead)·어두운 장(invert)을 켜고 끄거나(on), 보통(look 'normal' — 둘 다 끔). 그 장의 `<!-- _class: … -->` 한 줄만 고친다 —
 * 다른 낱말은 그대로, 남는 낱말이 없으면 그 줄을 지우고, 없으면 장 맨 앞에 넣는다. 색은 적지 않는다 (스타일이 정한다). {lines, line(장 맨 앞)}
 */
export function setSlideLook(lines, span, look, on = true) {
  const [a, b] = trimmed(lines, span);
  const fenced = fencedLines(lines);
  let at = -1;
  for (let n = a; n <= b; n++) if (!fenced[n - 1] && CLASS_LINE.test(lines[n - 1])) at = n;   // 둘이면 마지막 것이 듣는다
  const words = at > 0 ? CLASS_LINE.exec(lines[at - 1])[1].replace(/^['"]|['"]$/g, '').split(/\s+/).filter(Boolean) : [];
  const kept = words.filter((w) => look === 'normal' ? !SLIDE_LOOKS.includes(w) : w !== look);
  const want = look !== 'normal' && on ? [...kept, look] : kept;
  const order = [...want.filter((w) => w === 'lead'), ...want.filter((w) => w === 'invert'), ...want.filter((w) => !SLIDE_LOOKS.includes(w))];
  const next = lines.slice();
  const top = slideTop(lines, a, b);
  if (at > 0) {
    if (order.length) next[at - 1] = `<!-- _class: ${order.join(' ')} -->`;
    else next.splice(at - 1, blank(lines[at]) && (at === top || blank(lines[at - 2])) ? 2 : 1);
  } else if (order.length) next.splice(top - 1, 0, `<!-- _class: ${order.join(' ')} -->`, ...(blank(lines[top - 1]) ? [] : ['']));
  return { lines: next, line: top };
}

/** 장 [a, b] 의 `<!-- _class -->` 낱말 — 장 모양 메뉴의 표시 (이어진 class 는 화면의 section 에서 본다) */
export function slideClassWords(lines, span) {
  const [a, b] = trimmed(lines, span);
  const fenced = fencedLines(lines);
  let words = null;
  for (let n = a; n <= b; n++) if (!fenced[n - 1] && CLASS_LINE.test(lines[n - 1])) words = CLASS_LINE.exec(lines[n - 1])[1].replace(/^['"]|['"]$/g, '').split(/\s+/).filter(Boolean);
  return words;
}

/** 장의 줄을 나눈다: 제목, 칸들, 칸 밖의 글, 남길 지시어·노트. 코드 블록 안은 글이다 */
function slideParts(lines) {
  const fenced = fencedLines(lines);
  const parts = { title: null, cells: [], loose: [], kept: [] };
  let cell = null;
  for (let i = 0; i < lines.length; i++) {
    const s = lines[i];
    if (cell && !fenced[i] && CELL_END.test(s)) {
      parts.cells.push(cell);
      cell = null;
    } else if (cell) cell.body.push(s);
    else if (!fenced[i] && CELL_HEAD.test(s.trim())) cell = { head: s.trim(), body: [] };
    else if (!fenced[i] && COMMENT_OPEN.test(s)) {
      const start = i;
      while (i < lines.length - 1 && !lines[i].includes('-->')) i += 1;
      if (!SLIDE_SHAPE.test(lines[start])) parts.kept.push(...lines.slice(start, i + 1));
    } else if (!fenced[i] && !parts.title && /^#{1,2}\s/.test(s)) parts.title = s;
    else parts.loose.push(s);
  }
  if (cell) parts.cells.push(cell);
  return parts;
}

const trimBlank = (body) => {
  const out = body.slice();
  while (out.length && blank(out[0])) out.shift();
  while (out.length && blank(out.at(-1))) out.pop();
  return out;
};

/**
 * 장 [a, b] 를 템플릿으로 바꾼다 (D101). 글은 지우지 않는다: 제목은 제목 자리에, 칸의 글은 차례대로 새 칸에, 칸 밖의 글은 다음 칸에,
 * 못 담는 글은 맨 아래 칸(칸이 없는 템플릿이면 본문)에 남는다. 지시어는 템플릿의 것을 쓰고 노트는 남긴다.
 * samples: 어느 템플릿에든 있는 안내 글 — 고치지 않은 안내 글은 옮기지 않는다. {lines, line(고칠 첫 줄)}
 */
export function applyTemplate(lines, span, template, samples = new Set()) {
  const [start, end] = trimmed(lines, span);
  const top = slideTop(lines, start, end);
  const old = slideParts(lines.slice(top - 1, end));
  const own = (body) => trimBlank(body).filter((s) => s.trim() && !samples.has(s.trim())).length > 0;
  const blocks = [...(own(old.loose) ? [trimBlank(old.loose)] : []), ...old.cells.filter((c) => own(c.body)).map((c) => trimBlank(c.body))];
  const headMark = /^#{1,2}\s/;
  const titled = old.title && !samples.has(old.title.trim());
  const shape = template.filter((s) => SLIDE_SHAPE.test(s));
  const out = [...shape, ...old.kept.filter((s) => /^<!--\s*_?\w+:/.test(s) || !COMMENT_OPEN.test(s)).filter((s) => !shape.includes(s))];
  if (out.length) out.push('');
  const fresh = slideParts(template);
  const title = fresh.title ?? template.find((s) => headMark.test(s));
  if (title) out.push(titled ? `${title.split(/\s/)[0]} ${old.title.replace(headMark, '').trim()}` : title, '');
  else if (titled) out.push(old.title, '');
  if (fresh.cells.length) {
    const body = trimBlank(fresh.loose);
    if (body.length) out.push(...body, '');
    fresh.cells.forEach((cell, i) => {
      const last = i === fresh.cells.length - 1;
      const mine = last ? blocks.slice(i) : blocks.slice(i, i + 1);
      out.push(cell.head, ...(mine.length ? mine.flatMap((b, n) => (n ? ['', ...b] : b)) : trimBlank(cell.body)), ':::', '');
    });
    out.pop();
  } else {
    const body = blocks.length ? blocks.flatMap((b, n) => (n ? ['', ...b] : b)) : trimBlank(fresh.loose);
    out.push(...body);
  }
  const notes = old.kept.filter((s) => !/^<!--\s*_?\w+:/.test(s) && COMMENT_OPEN.test(s));
  if (notes.length) out.push('', ...notes);
  while (out.length && blank(out.at(-1))) out.pop();
  const lead = top > start ? [''] : [];
  const next = lines.slice();
  next.splice(top - 1, end - top + 1, ...lead, ...out);
  return { lines: next, line: top + lead.length + firstText(out) };
}

/** 맨 앞 설정의 key 를 value 로 — 없으면 끝에 넣는다. 맨 앞 설정이 없으면 그대로 */
export function setFrontKey(lines, key, value) {
  if (lines[0]?.trim() !== '---') return lines;
  const end = lines.findIndex((s, i) => i > 0 && s.trim() === '---');
  if (end < 0) return lines;
  const next = lines.slice();
  const at = lines.slice(1, end).findIndex((s) => s.startsWith(`${key}:`));
  if (at >= 0) next[at + 1] = `${key}: ${value}`;
  else next.splice(end, 0, `${key}: ${value}`);
  return next;
}

/** 장 [a, b] 뒤에 제목만 있는 새 장을 넣는다. {lines, line(새 제목 줄)} */
export function addSlide(lines, span, title) {
  const [, end] = trimmed(lines, span);
  const next = lines.slice();
  next.splice(end, 0, '', '---', '', `## ${title}`);
  return { lines: next, line: end + 4 };
}

/** 장 [a, b] 를 바로 뒤에 복제한다. {lines, line(복제한 장의 첫 줄)} */
export function duplicateSlide(lines, span) {
  const [start, end] = trimmed(lines, span);
  const next = lines.slice();
  next.splice(end, 0, '', '---', '', ...lines.slice(start - 1, end));
  return { lines: next, line: end + 4 };
}

/** spans[i] 장을 앞(-1)·뒤(+1) 장과 맞바꾼다 — 사이의 --- 줄은 그대로. {lines, line(옮긴 장의 첫 줄)}, 끝이면 {error: 'edge'} */
export function moveSlide(lines, spans, i, dir) {
  if (!spans[i + dir]) return { error: 'edge' };
  const [front, back] = dir < 0 ? [spans[i + dir], spans[i]] : [spans[i], spans[i + dir]];
  const [x1, x2] = trimmed(lines, front);
  const [y1, y2] = trimmed(lines, back);
  // 구분 줄 없이 제목으로 갈리는 장은 제목이 있어야 다른 장에 붙지 않는다. 빈 장은 옮길 글이 없다
  const ruled = lines.slice(x2, y1 - 1).some((s) => RULE_LINE.test(s));
  const headed = (n) => /^#{1,6}\s/.test(lines[n - 1]);
  if (blank(lines[x1 - 1]) || blank(lines[y1 - 1]) || (!ruled && !(headed(x1) && headed(y1)))) return { error: 'edge' };
  const next = [...lines.slice(0, x1 - 1), ...lines.slice(y1 - 1, y2), ...lines.slice(x2, y1 - 1), ...lines.slice(x1 - 1, x2), ...lines.slice(y2)];
  return { lines: next, line: dir < 0 ? x1 : x1 + (y2 - y1 + 1) + (y1 - 1 - x2) };
}

/** spans[i] 장을 구분 줄과 함께 지운다. {lines, line(지운 뒤 그 자리의 장)}, 하나뿐이면 {error: 'only'} */
export function deleteSlide(lines, spans, i) {
  if (spans.length < 2) return { error: 'only' };
  const next = lines.slice();
  if (i < spans.length - 1) {
    const [a] = spans[i];
    next.splice(a - 1, spans[i + 1][0] - a);
    return { lines: next, line: trimmed(next, [a, a + spans[i + 1][1] - spans[i + 1][0]])[0] };
  }
  const [, from] = trimmed(lines, spans[i - 1]);   // 앞 장의 글 뒤부터 (--- 줄이 있으면 그 줄도)
  next.splice(from, lines.length - from, '');
  return { lines: next, line: trimmed(next, spans[i - 1])[0] };
}

// ---- 장 모아 보기 (sorter.js, D243): 여러 장을 한 번에 --------------------------------------

/**
 * 장들을 order 의 차례로 다시 쓴다 — 빠진 번호는 지우고, 두 번 나온 번호는 복제한다. 장 사이의 줄(--- 와 빈 줄)은 자리에 그대로 두고 장의 글만 바꿔 놓는다
 * (모자라면 마지막 사이 줄, 장이 하나뿐이던 문서는 '---'). 맨 앞 설정과 끝의 빈 줄도 그대로.
 * {lines, starts(새 차례의 장마다 첫 줄)}. 빈 장이 있거나, 구분 줄 없이 제목으로 갈리는데 제목 없는 장이 있으면 {error: 'edge'}, 다 지우면 {error: 'only'}
 */
export function arrangeSlides(lines, spans, order) {
  if (!order.length) return { error: 'only' };
  const seg = spans.map((s) => trimmed(lines, s));
  if (seg.some(([a]) => blank(lines[a - 1]))) return { error: 'edge' };
  const gaps = seg.slice(1).map(([a], i) => lines.slice(seg[i][1], a - 1));
  const ruled = gaps.every((g) => g.some((s) => RULE_LINE.test(s)));
  if (!ruled && !order.every((i) => /^#{1,6}\s/.test(lines[seg[i][0] - 1]))) return { error: 'edge' };
  const out = lines.slice(0, seg[0][0] - 1);
  const starts = [];
  order.forEach((i, k) => {
    if (k) out.push(...(gaps[k - 1] ?? gaps[gaps.length - 1] ?? ['', '---', '']));
    starts.push(out.length + 1);
    out.push(...lines.slice(seg[i][0] - 1, seg[i][1]));
  });
  out.push(...lines.slice(seg[seg.length - 1][1]));
  return { lines: out, starts };
}

const HIDDEN_LINE = /^\s*<!--\s*_?hidden\s*:\s*(?:true|yes)\s*-->\s*$/i;

/** 장 indices 를 숨긴다(on) · 다시 보인다 — 장의 첫 줄에 <!-- hidden: true --> 를 쓰거나 그 줄을 지운다. {lines} */
export function setSlidesHidden(lines, spans, indices, on) {
  const next = lines.slice();
  for (const i of [...new Set(indices)].sort((x, y) => y - x)) {   // 뒤에서부터 — 앞 장의 줄 번호가 바뀌지 않게
    const [a, b] = trimmed(lines, spans[i]);
    const at = lines.slice(a - 1, b).findIndex((s) => HIDDEN_LINE.test(s));
    if (on && at < 0) next.splice(a - 1, 0, '<!-- hidden: true -->', '');
    else if (!on && at >= 0) next.splice(a - 1 + at, blank(next[a + at]) && a + at < b ? 2 : 1);
  }
  return { lines: next };
}

// ---- 칸 다루기 (D116) ----------------------------------------------------------------

/** 칸 머리 줄의 꾸밈 낱말 가운데 상자의 모양을 정하는 것 — 하나만 쓴다. center 같은 나머지는 그대로 둔다 */
export const CELL_LOOKS = ['card', 'accent', 'dark', 'note', 'kpi'];

/** 줄 n 이 든 칸 {head, end} (머리 줄과 닫는 줄). 칸 밖이면 null */
export function cellAt(lines, n) {
  const fenced = fencedLines(lines);
  let head = 0;
  for (let i = n; i >= 1; i--) {
    if (fenced[i - 1]) continue;
    const s = lines[i - 1].trim();
    if (CELL_HEAD.test(s)) {
      head = i;
      break;
    }
    if (CELL_END.test(s) && i !== n) return null;
    if (RULE_LINE.test(s) && !lines[i - 2]?.trim()) return null;
  }
  if (!head) return null;
  for (let i = head + 1; i <= lines.length; i++) {
    if (!fenced[i - 1] && CELL_END.test(lines[i - 1].trim())) return { head, end: i };
  }
  return null;
}

/** 장 [a, b] 의 칸들 [{head, end}] */
export function cellsOf(lines, [a, b]) {
  const fenced = fencedLines(lines);
  const out = [];
  for (let n = a; n <= b; n++) {
    if (!fenced[n - 1] && CELL_HEAD.test(lines[n - 1].trim())) {
      const cell = cellAt(lines, n);
      if (cell) out.push(cell);
    }
  }
  return out;
}

/** 칸의 꾸밈을 look 으로 바꾼다 (빈 글자면 뗀다). 머리 줄 한 줄만 고친다 */
export function setCellLook(lines, n, look) {
  const cell = cellAt(lines, n);
  if (!cell) return { error: 'not-cell' };
  const parts = lines[cell.head - 1].trim().split(/\s+/);
  const kept = parts.filter((w, i) => i < 2 || !CELL_LOOKS.includes(w));
  const next = lines.slice();
  next[cell.head - 1] = [...kept.slice(0, 2), ...(look ? [look] : []), ...kept.slice(2)].join(' ');
  return { lines: next, line: n };
}

/** 칸의 글을 앞(-1)·뒤(+1) 칸과 맞바꾼다 — 칸 이름과 꾸밈은 그 자리에 둔다 */
export function swapCell(lines, span, n, dir) {
  const cells = cellsOf(lines, span);
  const i = cells.findIndex((c) => n >= c.head && n <= c.end);
  const other = cells[i + dir];
  if (i < 0) return { error: 'not-cell' };
  if (!other) return { error: 'edge' };
  const [x, y] = dir < 0 ? [other, cells[i]] : [cells[i], other];
  const body = (c) => lines.slice(c.head, c.end - 1);
  const next = [...lines.slice(0, x.head), ...body(y), ...lines.slice(x.end - 1, y.head), ...body(x), ...lines.slice(y.end - 1)];
  const before = dir < 0 ? x : x;
  const line = dir < 0 ? x.head + 1 : x.head + 1 + body(y).length + (y.head - (x.end - 1)) ;
  return { lines: next, line: Math.max(before.head + 1, line) };
}

/** 칸을 비운다 — 머리 줄과 닫는 줄은 남는다 */
export function clearCell(lines, n) {
  const cell = cellAt(lines, n);
  if (!cell) return { error: 'not-cell' };
  return { lines: [...lines.slice(0, cell.head), ...lines.slice(cell.end - 1)], line: cell.head };
}

/**
 * 칸의 줄 at 부터 칸 끝까지를 같은 배치의 새 장으로 옮긴다 (넘친 칸 — 사용자가 고를 때만, D116). 새 장의 다른 칸은 비어 있고 제목은 '제목 (이어서)' 처럼.
 * {lines, line(옮긴 글의 첫 줄)}
 */
export function splitCell(lines, span, at, more) {
  const cell = cellAt(lines, at);
  if (!cell || at <= cell.head) return { error: 'not-cell' };
  const [start, end] = trimmed(lines, span);
  const moved = lines.slice(at - 1, cell.end - 1);
  while (moved.length && blank(moved[0])) moved.shift();
  while (moved.length && blank(moved.at(-1))) moved.pop();
  if (!moved.length) return { error: 'not-cell' };
  const cells = cellsOf(lines, span);
  const copy = [];
  let n = start;
  let first = 0;
  for (const c of cells) {
    copy.push(...lines.slice(n - 1, c.head));
    if (c.head === cell.head) {
      first = copy.length + 1;
      copy.push(...moved);
    }
    copy.push(lines[c.end - 1]);
    n = c.end + 1;
  }
  copy.push(...lines.slice(n - 1, end).filter((s) => !NOTE_LINE.test(s) || SLIDE_SHAPE.test(s)));
  const title = copy.findIndex((s) => /^#{1,6}\s/.test(s));
  if (title >= 0) copy[title] = `${copy[title]} ${more}`;
  while (copy.length && blank(copy.at(-1))) copy.pop();
  let keep = at - 1;
  while (keep > cell.head && blank(lines[keep - 1])) keep -= 1;
  const next = [...lines.slice(0, keep), ...lines.slice(cell.end - 1, end), '', '---', '', ...copy, ...lines.slice(end)];
  return { lines: next, line: keep + (end - cell.end + 1) + 3 + first };
}

/** 장 [a, b] 의 발표자 노트 (지시어가 아닌 주석 줄). 줄 번호와 글, 없으면 null */
export function noteOf(lines, [a, b]) {
  const fenced = fencedLines(lines);
  for (let n = a; n <= b; n++) {
    const s = lines[n - 1] ?? '';
    if (fenced[n - 1] || !NOTE_LINE.test(s) || SLIDE_SHAPE.test(s.trim()) || /^<!--\s*_?[\w-]+:/.test(s.trim())) continue;
    return { n, text: s.trim().replace(/^<!--\s*/, '').replace(/\s*-->$/, '') };
  }
  return null;
}

/** 장의 노트를 쓴다. 빈 글자면 지운다. 없으면 장 끝에 더한다 */
export function setNote(lines, span, text) {
  const body = text.replace(/--+>/g, '→').trim();
  const found = noteOf(lines, span);
  const next = lines.slice();
  if (found) {
    if (body) next[found.n - 1] = `<!-- ${body} -->`;
    else next.splice(found.n - 1, 1);
    return { lines: next, line: found.n };
  }
  if (!body) return { lines: next, line: span[0] };
  const [, end] = trimmed(lines, span);
  next.splice(end, 0, '', `<!-- ${body} -->`);
  return { lines: next, line: end + 2 };
}

/** 그림 줄의 폭을 바꾼다. 그림 줄이 아니면 null */
export function setImageWidth(line, width) {
  const m = /^(\s*!\[)(?:w:\d+\s*)?(.*)$/.exec(line);
  if (!m) return null;
  return `${m[1]}w:${width}${m[2].startsWith(']') ? '' : ' '}${m[2]}`;
}

/** 그림 줄에 적힌 폭. 없으면 0 */
export const imageWidth = (line) => Number(/^\s*!\[w:(\d+)/.exec(line)?.[1] ?? 0);
