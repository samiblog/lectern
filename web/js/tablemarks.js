// 표 스타일의 표시 줄 (D267, DOM 없음): 원문에서 그 표의 줄과 문서의 기본 줄을 찾고, 고친 줄 배열을 돌려준다. 저장은 lineedit.js 가.
// 표 점검은 tools/edges/tablemarks_cases.js.
//
// - '<!-- 표: 스타일 4 진한 머리행 -->' — 바로 아래의 표 하나. 표의 캡션 위에 적어도 읽는다. Lectern 은 표 바로 위에 붙여 쓴다 (표와 한 덩어리라 함께 옮겨진다).
// - '<!-- 모든 표: 스타일 2 세 줄 -->' — 이 문서의 표 모두. 문서 위쪽(제목 아래)에 둔다. 처음 나온 줄만.
// - 번호 대신 이름으로 적어도 된다 ('<!-- 표: 스타일 격자 -->'). 영어는 '<!-- table: style 4 -->'·'<!-- all tables: style 2 -->'.
// - '스타일'이 없는 주석('<!-- 표: 나중에 채움 -->')은 표시가 아니다.
// - 다른 Markdown 앱에서는 주석이라 보이지 않는다.

import { isBlank, frontEnd, fencesOf, fenceAt } from './lineops.js';

/** 번호마다의 이름 [안쪽 이름(class), 한국어, 영어] — 번호는 바꾸지 않는다, 새 것은 뒤에. 화면의 이름은 tablestyles.js */
export const TABLE_NAMES = [
  ['plain', '기본', 'Default'], ['lines', '세 줄', 'Three rules'], ['stripe', '줄무늬', 'Stripes'], ['solid', '진한 머리행', 'Dark header'],   // i18n-ok (표시 줄의 말)
  ['soft', '옅은 머리행', 'Light header'], ['grid', '격자', 'Grid'], ['first', '첫 열 강조', 'First column'], ['total', '합계 강조', 'Totals'],   // i18n-ok (표시 줄의 말)
  ['air', '넓은 간격', 'Airy'], ['dense', '촘촘하게', 'Compact'],   // i18n-ok (표시 줄의 말)
];

const squash = (s) => String(s).toLowerCase().replace(/[\s_-]+/g, '');
/** 값 → 번호 (모르면 0). 번호·'4 진한 머리행'·이름 */
export function tableNumber(value) {
  const v = String(value ?? '').trim();
  const lead = /^(\d+)/.exec(v);
  if (lead) return TABLE_NAMES[Number(lead[1]) - 1] ? Number(lead[1]) : 0;
  return v ? TABLE_NAMES.findIndex((names) => names.some((x) => squash(x) === squash(v))) + 1 : 0;
}

const MARK = /^([ \t]*(?:>[ \t]?)*[ \t]*)<!--[ \t]*(모든[ \t]*표|표|all[ \t]+tables|tables?)[ \t]*[:：][ \t]*(?:스타일|style)(?:[ \t]*[:：=][ \t]*|[ \t]+)(.+?)[ \t]*-->[ \t]*$/i;   // i18n-ok (표시 줄의 말)

/** 표시 줄이면 {all: 문서의 표 모두인지, n: 번호 (모르면 0), lead: 앞의 인용·들여쓰기}, 아니면 null */
export function tableMark(line) {
  const m = MARK.exec(line ?? '');
  return m ? { all: !/^(?:표|table)$/i.test(m[2]), n: tableNumber(m[3]), lead: m[1] } : null;   // i18n-ok
}

const own = (line) => { const m = tableMark(line); return !!m && !m.all; };
const empty = (s) => isBlank(s) || /^[ \t]*(?:>[ \t]*)+$/.test(s);
const above = (lines, n) => {   // 줄 n 위의 첫 글 줄 (없으면 0)
  let k = n - 1;
  while (k >= 1 && empty(lines[k - 1])) k -= 1;
  return Math.max(0, k);
};
const CAPTION = /^[ \t]*(?:>[ \t]*)*(?:\*\*)?[〈<]?(?:표|Table)[ \t]*\d{1,4}(?=\.|:|-|[〉>]|\*\*)/;   // i18n-ok (원문의 캡션 낱말 — refs.js 의 CAPTION 과 같게)
/** 표의 캡션 줄인지 — 표시 줄은 캡션을 건너 그 아래의 표에 듣는다 (markdown.js) */
export const isTableCaption = (line) => CAPTION.test(line ?? '');

/** 머리행이 head 인 표 바로 위의 표시 줄 (빈 줄은 건넌다, 캡션은 건너지 않는다) — 없으면 0. 표와 함께 지우고 옮길 줄이다 */
export function markAbove(lines, head) {
  const n = above(lines, head);
  return n && own(lines[n - 1]) ? n : 0;
}

/** 머리행이 head 인 표의 표시 줄 — 표 바로 위, 없으면 캡션 위. 없으면 0 */
export function markOf(lines, head) {
  const near = markAbove(lines, head);
  if (near) return near;
  const cap = above(lines, head);
  return cap && isTableCaption(lines[cap - 1]) ? markAbove(lines, cap) : 0;
}

/** 문서의 기본 줄 — 처음 나온 것 (코드 블록 안의 예시는 빼고). 없으면 0 */
export function allMark(lines) {
  let fences = null;
  for (let i = frontEnd(lines); i < lines.length; i++) {
    if (!tableMark(lines[i])?.all) continue;
    fences ??= fencesOf(lines);
    if (!fenceAt(fences, i + 1)) return i + 1;
  }
  return 0;
}

/** 표시 줄이 따로 있는 표의 수 */
export function ownCount(lines) {
  const fences = fencesOf(lines);
  return lines.filter((s, i) => own(s) && !fenceAt(fences, i + 1)).length;
}

/** 표시 줄의 글 — 번호 뒤에 이름 (원문만 보고도 무엇인지 안다) */
export function markText(n, all, en = false) {
  const name = `${n} ${TABLE_NAMES[n - 1][en ? 2 : 1]}`;
  return en ? `<!-- ${all ? 'all tables' : 'table'}: style ${name} -->` : `<!-- ${all ? '모든 표' : '표'}: 스타일 ${name} -->`;   // i18n-ok (표시 줄의 말)
}

/** 줄 n 을 지운다 — 위아래가 다 빈 줄이면 빈 줄 하나도 (표시 줄을 지운 자리에 빈 줄이 겹치지 않게) */
function drop(lines, n) {
  const next = lines.slice();
  const gap = n > 1 && n < lines.length && empty(lines[n - 2]) && empty(lines[n]);
  next.splice(n - 1, gap ? 2 : 1);
  return next;
}

/** 머리행이 head 인 표의 표시 줄을 번호 n 으로 (null 이면 지운다) — {lines, head: 고친 뒤의 머리행 줄} */
export function setMark(lines, head, n, en = false) {
  const at = markOf(lines, head);
  if (n == null) {
    if (!at) return { lines, head };
    const next = drop(lines, at);
    return { lines: next, head: head - (lines.length - next.length) };
  }
  const next = lines.slice();
  if (at) {
    next[at - 1] = tableMark(lines[at - 1]).lead + markText(n, false, en);
    return { lines: next, head };
  }
  const lead = /^[ \t]*(?:>[ \t]?)*[ \t]*/.exec(lines[head - 1])[0];
  next.splice(head - 1, 0, lead + markText(n, false, en));
  return { lines: next, head: head + 1 };
}

const DIAGRAMS = /^[ \t]*<!--[ \t]*(?:도해|diagrams?)[ \t]*[:：].*-->[ \t]*$/i;   // i18n-ok (표시 줄의 말)
const TITLE = /^ {0,3}#[ \t]+\S/;

/** 문서의 기본 줄을 번호 n 으로 (null 이면 지운다) — {lines, head}. 없으면 도해의 기본 줄 아래, 그것도 없으면 제목 아래에 */
export function setAll(lines, head, n, en = false) {
  const at = allMark(lines);
  const moved = (next, from) => ({ lines: next, head: head + (from < head ? next.length - lines.length : 0) });
  if (n == null) return at ? moved(drop(lines, at), at) : { lines, head };
  const text = markText(n, true, en);
  if (at) return { lines: lines.map((s, i) => (i === at - 1 ? text : s)), head };
  const front = frontEnd(lines);
  const fences = fencesOf(lines);
  const diagrams = lines.findIndex((s, i) => i >= front && DIAGRAMS.test(s) && !fenceAt(fences, i + 1)) + 1;
  let first = front + 1;
  while (first <= lines.length && isBlank(lines[first - 1])) first += 1;
  const title = TITLE.test(lines[first - 1] ?? '') ? first : 0;
  const after = diagrams || title || front;   // 이 줄 아래에
  const next = lines.slice();
  const lower = lines[after] ?? '';   // 그다음 줄
  if (diagrams) next.splice(after, 0, text);
  else next.splice(after, 0, ...(after ? [''] : []), text, ...(isBlank(lower) && after < lines.length ? [] : ['']));
  return moved(next, after);
}
