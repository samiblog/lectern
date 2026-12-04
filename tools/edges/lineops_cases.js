// lineops.js 의 계산 점검 (structure.py 가 페이지 안에서 돌린다 — m: lineops.js, 끝에서 {n, fails} 를 돌려준다).
const { diffRange, planNew, insertLine, splitLine, joinLine, duplicateLine, indentItem, outdentItem, moveLines, deleteLines } = m;
let n = 0;
const fails = [];
const L = (s) => s.split('\n');
const eq = (got, want, name) => {
  n += 1;
  const show = (x) => (Array.isArray(x) ? x.join('\n') : JSON.stringify(x));
  if (show(got) !== show(want)) fails.push(`${name}: ${show(got)} ≠ ${show(want)}`);
};
const split = (line) => {
  const p = /^((?:[ \t]*>[ \t]?)*[ \t]*(?:[-*+] |\d+[.)] |#{1,6} )?)(.*)$/.exec(line);
  return { head: p[1], body: p[2], tail: '' };
};
const plain = (l) => ({ head: '', body: l, tail: '' });

// 줄 추가
const add = (s, at, below, text, o) => {
  const l = L(s);
  const p = planNew(l, at, below, o);
  return p.error ? p : insertLine(l, p, text).lines;
};
eq(add('- a\n- b\n', 1, true, 'x'), L('- a\n- x\n- b\n'), '글머리 아래');
eq(add('- a\n  - c\n- b\n', 1, true, 'x'), L('- a\n  - c\n- x\n- b\n'), '하위 항목 뒤에');
eq(add('- a\n- b\n', 2, false, 'x'), L('- a\n- x\n- b\n'), '글머리 위');
eq(add('1. a\n2. b\n3. c\n', 1, true, 'x'), L('1. a\n2. x\n3. b\n4. c\n'), '번호 아래');
eq(add('1. a\n2. b\n', 1, false, 'x'), L('1. x\n2. a\n3. b\n'), '번호 위');
eq(add('1. a\n1. b\n', 1, true, 'x'), L('1. a\n1. x\n1. b\n'), '모두 같은 번호');
eq(add('5. a\n6. b\n', 2, true, 'x'), L('5. a\n6. b\n7. x\n'), '5 부터 시작');
eq(add('9. a\n   more\n10. b\n', 1, true, 'x'), L('9. a\n   more\n10. x\n11. b\n'), '9 뒤에');
eq(add('8. a\n9. b\n   more\n', 1, true, 'x'), L('8. a\n9. x\n10. b\n    more\n'), '자릿수가 늘면 안쪽 줄도');
eq(add('- [x] a\n', 1, true, 'x'), L('- [x] a\n- [ ] x\n'), '할 일');
eq(add('- a\n\n- b\n', 1, true, 'x'), L('- a\n\n- x\n\n- b\n'), '빈 줄로 띄운 목록');
eq(add('para\n\nnext\n', 1, true, 'x'), L('para\n\nx\n\nnext\n'), '문단 아래');
eq(add('para\n\nnext\n', 3, false, 'x'), L('para\n\nx\n\nnext\n'), '문단 위');
eq(add('para', 1, true, 'x'), L('para\n\nx'), '끝 줄바꿈 없는 파일');
eq(add('para\n', 1, true, 'x'), L('para\n\nx\n'), '파일 끝');
eq(add('# t\ntext\n', 1, true, 'x'), L('# t\n\nx\n\ntext\n'), '붙은 제목');
eq(add('# t\n\ntext\n', 1, true, 'x'), L('# t\n\nx\n\ntext\n'), '제목 아래');
eq(add('a\nb\nc\n', 2, true, 'x'), L('a\nb\nc\n\nx\n'), '나눠 쓴 문단은 그 뒤에');
eq(add('> a\n> b\n\nz\n', 1, true, 'x'), L('> a\n> b\n>\n> x\n\nz\n'), '인용');
eq(add('> [!NOTE]\n> a\n', 2, false, 'x'), L('> [!NOTE]\n> x\n>\n> a\n'), '강조글 위');
eq(add('> - a\n> - b\n', 1, true, 'x'), L('> - a\n> - x\n> - b\n'), '인용 속 목록');
eq(add('|a|b|\n|-|-|\n|1|2|\n', 3, true, 'x'), { error: 'table' }, '표');
eq(add('```\n  a\nb\n```\n', 2, true, 'x', { parts: { head: '', body: '  a' } }), L('```\n  a\nx\nb\n```\n'), '코드 블록');
eq(add('x\ny\n', 1, true, 'z', { code: true }), L('x\nz\ny\n'), '코드 화면');

// 나누기
const sp = (s, at, off, o = {}) => {
  const r = splitLine(L(s), at, off, { split, ...o });
  return r.error ? r : r.lines;
};
eq(sp('- abc def\n  - kid\n', 1, 4), L('- abc\n- def\n  - kid\n'), '항목 나누기 — 하위 항목은 뒤 글을 따름');
eq(sp('1. abc def\n2. z\n', 1, 4), L('1. abc\n2. def\n3. z\n'), '번호 나누기');
eq(sp('abc def\n\nz\n', 1, 4), L('abc\n\ndef\n\nz\n'), '문단 나누기');
eq(sp('abc def\nnext\n\nz\n', 1, 4), L('abc\n\ndef\nnext\n\nz\n'), '나눠 쓴 문단 나누기');
eq(sp('## abc def\n\nz\n', 1, 4), L('## abc\n\ndef\n\nz\n'), '제목 나누기');
eq(sp('> abc def\n', 1, 4), L('> abc\n>\n> def\n'), '인용 나누기');

// 복제
const dup = (s, at, o = {}) => {
  const r = duplicateLine(L(s), at, { split, ...o });
  return r.error ? r : [r.lines.join('\n'), r.line, r.offset];
};
eq(dup('- a\n- b\n', 1), ['- a\n- a\n- b\n', 2, 1], '항목 복제');
eq(dup('1. a\n2. b\n', 1), ['1. a\n2. a\n3. b\n', 2, 1], '번호 복제');
eq(dup('## a\n\nz\n', 1), ['## a\n\n## a\n\nz\n', 3, 1], '제목 복제');
eq(dup('a\n\nz\n', 1), ['a\n\na\n\nz\n', 3, 1], '문단 복제');
eq(dup('|a|\n|-|\n|1|\n', 3), { error: 'table' }, '표는 복제하지 않음');

// 합치기
const jn = (s, at, o = {}) => {
  const r = joinLine(L(s), at, { split, ...o });
  return r.error ? r : [r.lines.join('\n'), r.line, r.offset];
};
eq(jn('- a\n- b\n', 2), ['- ab\n', 1, 1], '항목 합치기');
eq(jn('1. a\n2. b\n3. c\n', 2), ['1. ab\n2. c\n', 1, 1], '번호 합치기');
eq(jn('a\n\nb\n', 3), ['ab\n', 1, 1], '문단 합치기');
eq(jn('a\nb\n', 2), ['ab\n', 1, 1], '문단의 줄 합치기');
eq(jn('# a\n\nb\n', 3), { error: 'different' }, '제목과 문단');
eq(jn('- a\n\nb\n', 3), { error: 'different' }, '항목과 문단');
eq(jn('## a\n\n## b\n', 3), ['## ab\n', 1, 1], '같은 수준 제목');
eq(jn('## a\n\n### b\n', 3), { error: 'different' }, '다른 수준 제목');
eq(jn('- a\n  more\n', 2), ['- amore\n', 1, 1], '이어진 줄');
eq(jn('- a\n- b\n  - c\n', 2), ['- ab\n  - c\n', 1, 1], '하위 항목은 그대로');
eq(jn('a\n', 1), { error: 'different' }, '첫 줄');
eq(jn('```\na\nb\n```\n', 3, { split: plain }), ['```\nab\n```\n', 2, 1], '코드 줄');
eq(jn('```\na\n```\n', 2, { split: plain }), { error: 'different' }, '코드 블록의 첫 줄');
eq(jn('|a|\n|-|\n|1|\n\nz\n', 5), { error: 'different' }, '표 뒤의 문단');

// 레벨
const ind = (s, at) => {
  const r = indentItem(L(s), at);
  return r.error ? r : r.lines;
};
const out = (s, at) => {
  const r = outdentItem(L(s), at);
  return r.error ? r : r.lines;
};
eq(ind('- a\n- b\n', 2), L('- a\n  - b\n'), '안으로');
eq(ind('- a\n- b\n  - c\n', 2), L('- a\n  - b\n    - c\n'), '하위 항목도');
eq(ind('- a\n', 1), { error: 'first-item' }, '맨 앞 항목');
eq(ind('para\n', 1), { error: 'not-list' }, '문단');
eq(ind('1. a\n2. b\n3. c\n', 2), L('1. a\n   1. b\n2. c\n'), '번호 안으로');
eq(ind('- a\n  - x\n- b\n', 3), L('- a\n  - x\n  - b\n'), '앞 항목의 하위 목록에');
eq(ind('1. a\n   1. x\n2. b\n', 3), L('1. a\n   1. x\n   2. b\n'), '번호 하위 목록에');
eq(out('- a\n  - b\n', 2), L('- a\n- b\n'), '밖으로');
eq(out('- a\n', 1), { error: 'top-level' }, '맨 바깥');
eq(out('1. a\n   1. b\n2. c\n', 2), L('1. a\n2. b\n3. c\n'), '번호 밖으로');
eq(out('- a\n  - b\n    - c\n', 2), L('- a\n- b\n  - c\n'), '밖으로 — 하위 항목도');
eq(out('- a\n  - b\n  - c\n', 2), L('- a\n- b\n  - c\n'), '뒤 항목은 하위가 됨');
eq(out('1. a\n   1. b\n   2. c\n', 2), L('1. a\n2. b\n   1. c\n'), '남은 번호');

// 옮기기
const mv = (s, a, b, d, o) => {
  const r = moveLines(L(s), a, b, d, o);
  return r.error ? r : [r.lines.join('\n'), r.a, r.b];
};
eq(mv('- a\n- b\n', 2, 2, -1), ['- b\n- a\n', 1, 1], '항목 위로');
eq(mv('- a\n  - k\n- b\n', 1, 1, 1), ['- b\n- a\n  - k\n', 2, 2], '하위 항목과 아래로');
eq(mv('- a\n- b\n  - k\n', 2, 2, -1), ['- b\n  - k\n- a\n', 1, 1], '하위 항목과 위로');
eq(mv('- a\n', 1, 1, -1), { error: 'edge' }, '목록의 끝');
eq(mv('1. a\n2. b\n3. c\n', 3, 3, -1), ['1. a\n2. c\n3. b\n', 2, 2], '번호 다시 매김');
eq(mv('3. a\n4. b\n', 1, 1, 1), ['3. b\n4. a\n', 2, 2], '시작 번호 유지');
eq(mv('- a\n\n- b\n', 1, 1, 1), ['- b\n\n- a\n', 3, 3], '띄운 목록');
eq(mv('- a\n- b\n- c\n', 1, 2, 1), ['- c\n- a\n- b\n', 2, 3], '두 항목');
eq(mv('- a\n  - k\n- b\n- c\n', 2, 3, 1), { error: 'mixed' }, '수준이 다른 항목');
eq(mv('p1\n\np2\n\np3\n', 3, 3, -1), ['p2\n\np1\n\np3\n', 1, 1], '문단');
eq(mv('p1\n\np2\n', 3, 3, 1), { error: 'edge' }, '마지막 문단');
eq(mv('p1\n\nl1\nl2\nl3\n', 4, 4, -1), ['p1\n\nl2\nl1\nl3\n', 3, 3], '문단 안의 줄');
eq(mv('p1\n\nl1\nl2\n', 3, 3, -1), { error: 'edge' }, '문단 안의 맨 윗줄');
eq(mv('p1\n\nl1\nl2\n', 3, 4, -1), ['l1\nl2\n\np1\n', 1, 2], '문단 통째로');
eq(mv('---\nt: 1\n---\n\np1\n', 5, 5, -1), { error: 'edge' }, '머리 정보 위로는 못 감');
eq(mv('# a\n\ntext\n', 3, 3, -1), ['text\n\n# a\n', 1, 1], '제목 위로');
eq(mv('```\na\nb\nc\n```\n', 3, 3, -1), ['```\nb\na\nc\n```\n', 2, 2], '코드 줄');
eq(mv('```\na\nb\n```\n', 2, 2, -1), { error: 'edge' }, '코드 블록 안에서만');
eq(mv('x\n\n```\na\n\nb\n```\n', 4, 6, -1), ['```\na\n\nb\n```\n\nx\n', 2, 4], '코드 줄 전부면 블록째');
eq(mv('|a|\n|-|\n|1|\n|2|\n', 4, 4, -1), ['|a|\n|-|\n|2|\n|1|\n', 3, 3], '표의 행');
eq(mv('|a|\n|-|\n|1|\n|2|\n', 3, 3, -1), { error: 'edge' }, '표의 첫 행');
eq(mv('|a|\n|-|\n|1|\n', 1, 2, 1), { error: 'table-head' }, '머리행');
eq(mv('p\n\n|a|\n|-|\n|1|\n', 3, 5, -1), ['|a|\n|-|\n|1|\n\np\n', 1, 3], '표 통째로');
eq(mv('> [!NOTE]\n> a\n> b\n', 3, 3, -1), ['> [!NOTE]\n> b\n> a\n', 2, 2], '강조글 안');
eq(mv('> [!NOTE]\n> a\n> b\n', 2, 2, -1), { error: 'edge' }, '강조글 머리 위로는 못 감');
eq(mv('a\nb\nc\n', 2, 2, 1, { code: true }), ['a\nc\nb\n', 3, 3], '코드 화면');
eq(mv('a\nb\n', 2, 2, 1, { code: true }), { error: 'edge' }, '코드 화면의 끝');
eq(mv('Title\n===\n\np\n', 4, 4, -1), ['p\n\nTitle\n===\n', 1, 1], '밑줄 제목 위로');

// 지우기
const del = (s, a, b, o) => {
  const r = deleteLines(L(s), a, b, o);
  return r.error ? r : [r.lines.join('\n'), r.line, r.ask];
};
eq(del('a\n\nb\n\nc\n', 3, 3), ['a\n\nc\n', 3, false], '문단');
eq(del('a\n\nb\n', 3, 3), ['a\n', 2, false], '끝 문단');
eq(del('a\n\nb\n', 1, 1), ['b\n', 1, false], '첫 문단');
eq(del('# t\n\nb\n', 1, 1), ['b\n', 1, true], '제목은 물음');
eq(del('1. a\n2. b\n3. c\n', 2, 2), ['1. a\n2. c\n', 2, false], '번호 다시 매김');
eq(del('1. a\n2. b\n3. c\n', 1, 1), ['1. b\n2. c\n', 1, false], '첫 항목');
eq(del('- a\n  - k\n- b\n', 1, 1), ['- k\n- b\n', 1, false], '남는 하위 항목을 올림 (목록의 첫 항목 — 부모가 없다)');
// D189 — 지운 뒤 남은 줄의 종류·레벨·간격이 그대로 (사용자 보고 '위 아래의 스타일 또는 레벨이 변경')
eq(del('- a\n- b\n  - c\n- d\n', 2, 2), ['- a\n  - c\n- d\n', 2, false], '하위 항목은 레벨 그대로 앞 형제 아래로');
eq(del('- a\n  1. b\n  2. c\n\n     c2\n  3. d\n  4. e\n- f\n', 3, 3), ['- a\n  1. b\n\n  2. c2\n  3. d\n  4. e\n- f\n', 3, false], '둘째 문단이 항목 표시를 넘겨받음 — 아래 항목이 목록에서 빠지지 않는다');
eq(del('- a\n  - x\n\n    x2\n- b\n', 2, 2), ['- a\n  - x2\n- b\n', 2, false], '첫 항목의 둘째 문단이 표시를 넘겨받으면 사이의 빈 줄은 걷는다 (부모 목록이 띄워지지 않게)');
eq(del('* a\n  1. x\n  2. y\n     y2\n  3. z\n', 2, 3), ['* a\n  1. y2\n  2. z\n', 2, false], '넘겨받은 번호는 1 부터 — 2. 로 시작하면 위 문단의 글이 된다');
eq(del('- p\n  1. a\n     - x\n     - y\n\n  2. b\n\n  3. c\n', 2, 2), ['- p\n  - x\n  - y\n  1. b\n\n  2. c\n', 2, false], '다른 종류의 하위 항목을 올리면 뒤의 빈 줄을 걷고 번호는 1 부터');
eq(del('> a\n>\n> b\n\n> [!NOTE]\n> c\n', 3, 3), ['> a\n\n> [!NOTE]\n> c\n', 3, false], '빈 줄을 줄일 때 인용의 빈 줄을 지운다 — 아래 강조글이 위 인용에 붙지 않게');
eq(del('> [!TIP]\n> a\n> b\n', 1, 2), ['> [!TIP]\n> b\n', 2, false], '강조글의 첫 글 줄 — 머리 줄은 남는다');
eq(del('# h\n\n> [!NOTE]\n> 1. a\n> 2. b\n', 1, 4), ['> [!NOTE]\n> 1. b\n', 1, true], '범위 가운데의 강조글 머리 줄도 남는다');
eq(del('x\n\n```\n> [!NOTE]\n> a\n> b\n```\n', 4, 5), ['x\n\n```\n> b\n```\n', 4, false], '코드 블록 안의 > [!NOTE] 는 강조글 머리가 아니다');
eq(del('> [!NOTE]\n> - a\n\np\n\n> - e\n', 4, 4), ['> [!NOTE]\n> - a\n\n> - e\n', 4, false], '두 인용 사이의 글 — 인용은 따로');
eq(del('1. a\n2. b\n\np\n\n1. c\n2. d\n', 4, 4), ['1. a\n2. b\n3. c\n4. d\n', 3, false], '두 붙은 목록 사이의 글 — 붙은 목록 하나로, 번호는 이어서');
eq(del('> - a\n>   b\n\nc1\nc2\n', 2, 4), ['> - a\n\nc2\n', 3, false], '빈 줄째 지워도 아래 문단이 위 항목의 이어 쓴 줄이 되지 않는다');
eq(del('|a|\n|-|\n|1|\n\nz\n', 1, 2), { error: 'table-head' }, '머리행만');
eq(del('|a|\n|-|\n|1|\n|2|\n\nz\n', 3, 3), ['|a|\n|-|\n|2|\n\nz\n', 3, false], '표의 행');
eq(del('x\n\n|a|\n|-|\n|1|\n\nz\n', 3, 5), ['x\n\nz\n', 3, false], '표 전체');
eq(del('```\na\nb\n```\n', 2, 2), ['```\nb\n```\n', 2, false], '코드 줄');
eq(del('x\n\n```\na\nb\n```\n\nz\n', 4, 5), ['x\n\nz\n', 3, false], '코드 줄 전부');
eq(del('x\n\n```\na\nb\n```\n', 1, 4), { error: 'fence' }, '코드 블록 일부');
eq(del('x\n\n```\na\nb\n```\n\nz\n', 1, 5), ['z\n', 1, false], '문단부터 코드의 끝 줄까지 — ``` 줄은 고를 수 없으니 블록째 (D189)');
eq(del('x\n\n```\na\nb\n```\n\nz\n', 4, 8), ['x\n', 2, false], '코드의 첫 줄부터 뒤 문단까지 — 블록째 (D189)');
eq(del('x\n\n```\na\nb\nc\n```\n\nz\n', 5, 9), { error: 'fence' }, '코드 가운데부터 바깥까지는 여전히 막음');
eq(del('```\n\n\nb\n```\n', 2, 2), ['```\n\nb\n```\n', 2, false], '코드의 빈 줄은 줄이지 않음');
eq(del('a\nb\nc\nd\ne\nf\ng\nh\ni\nj\nk\nl\n', 1, 11), ['l\n', 1, true], '11줄은 물음');
eq(del('a\nb\nc\nd\ne\nf\ng\nh\ni\nj\nk\n', 1, 10), ['k\n', 1, false], '10줄은 묻지 않음');
eq(del('a\nb\n', 2, 2, { code: true }), ['a\n', 2, false], '코드 화면');
eq(del('a\n', 1, 2), ['', 1, false], '전부');
eq(del('> a\n>\n> b\n>\n> c\n', 3, 3), ['> a\n>\n> c\n', 3, false], '인용 안');
eq(del('```\n# x\n```\n', 2, 2), ['', 1, false], '코드의 # 줄은 제목이 아님');

// 다른 곳
eq(diffRange(L('a\nb\nc'), L('a\nx\nc')), { start: 2, before: ['b'], after: ['x'] }, '바뀐 줄');
eq(diffRange(L('a\nc'), L('a\nb\nc')), { start: 1, before: ['a'], after: ['a', 'b'] }, '넣기');
eq(diffRange(L('c'), L('b\nc')), { start: 1, before: ['c'], after: ['b', 'c'] }, '맨 앞에 넣기');
eq(diffRange(L('a\n\n\nb'), L('a\n\nb')), { start: 1, before: ['a', '', ''], after: ['a', ''] }, '빈 줄뿐이면 앞 글 줄까지');
// 문서 끝의 새 줄 (D106)
const { planEnd, shiftPlan } = m;
const atEnd = (s, text) => insertLine(L(s), planEnd(L(s)), text).lines;
eq(atEnd('', 'x'), L('x\n'), '빈 문서');
eq(atEnd('# 제목\n\n', 'x'), L('# 제목\n\nx\n\n'), '제목 뒤');
eq(atEnd('글\n', 'x'), L('글\n\nx\n'), '문단 뒤');
eq(atEnd('글', 'x'), L('글\n\nx'), '끝에 줄바꿈이 없는 문서');
eq(atEnd('- a\n- b\n', 'x'), L('- a\n- b\n- x\n'), '목록은 같은 레벨');
eq(atEnd('- a\n  - b\n', 'x'), L('- a\n  - b\n  - x\n'), '하위 목록은 같은 레벨');
eq(atEnd('1. a\n2. b\n', 'x'), L('1. a\n2. b\n3. x\n'), '번호 목록');
eq(atEnd('> [!NOTE]\n> 글\n', 'x'), L('> [!NOTE]\n> 글\n>\n> x\n'), '강조글은 박스 안');
eq(atEnd('| a |\n|---|\n| 1 |\n', 'x'), L('| a |\n|---|\n| 1 |\n\nx\n'), '표 뒤는 문단');
eq(atEnd('```\ncode\n```\n', 'x'), L('```\ncode\n```\n\nx\n'), '코드 블록 뒤는 문단');
eq(atEnd('$$\nx^2\n$$\n', 'y'), L('$$\nx^2\n$$\n\ny\n'), '수식 뒤는 문단');
eq(atEnd('글\n\n---\n', 'x'), L('글\n\n---\n\nx\n'), '구분선 뒤');
eq(atEnd('---\ntitle: a\n---\n', 'x'), L('---\ntitle: a\n---\n\nx\n'), '머리 설정만 있는 문서');
eq(atEnd('글\n\n\n\n', 'x'), L('글\n\nx\n\n\n\n'), '끝의 빈 줄은 건너뛴다');

// 블록의 앞뒤 (D117)
const { planBefore } = m;
const before = (s, n, text) => insertLine(L(s), planBefore(L(s), n), text).lines;
eq(before('글\n\n$$\nx\n$$\n', 3, 'y'), L('글\n\ny\n\n$$\nx\n$$\n'), '수식 위');
eq(before('$$\nx\n$$\n', 2, 'y'), L('y\n\n$$\nx\n$$\n'), '문서 맨 앞의 수식 위');
eq(insertLine(L('글\n\n$$\nx\n$$\n\n뒤\n'), planEnd(L('글\n\n$$\nx\n$$\n\n뒤\n'), 4), 'y').lines, L('글\n\n$$\nx\n$$\n\ny\n\n뒤\n'), '수식 아래');
eq(before('::: a\n```mermaid\ngraph TD\n```\n:::\n', 3, 'y'), L('::: a\ny\n\n```mermaid\ngraph TD\n```\n:::\n'), '칸 안의 블록 위');

// 빈 새 줄의 레벨 (D106)
const shifted = (s, at, dirs, text) => {
  const l = L(s);
  let p = planNew(l, at, true);
  for (const d of dirs) p = shiftPlan(l, p, d) ?? p;
  return insertLine(l, p, text).lines;
};
eq(shifted('- a\n', 1, [-1], 'x'), L('- a\n\nx\n'), '맨 바깥 항목은 문단이 된다');
eq(shifted('- a\n', 1, [1], 'x'), L('- a\n  - x\n'), '윗 항목의 하위로');
eq(shifted('- a\n', 1, [1, 1], 'x'), L('- a\n  - x\n'), '더 들어갈 수 없으면 그대로');
eq(shifted('- a\n  - b\n', 2, [-1], 'x'), L('- a\n  - b\n- x\n'), '한 레벨 밖으로');
eq(shifted('- a\n  - b\n', 2, [-1, -1], 'x'), L('- a\n  - b\n\nx\n'), '두 번이면 목록이 끝난다');
eq(shifted('1. a\n', 1, [1], 'x'), L('1. a\n   1. x\n'), '번호 항목의 하위');
eq(shifted('1. a\n   1. b\n', 2, [-1], 'x'), L('1. a\n   1. b\n2. x\n'), '번호 목록 밖으로');
eq(shifted('- a\n- b\n', 1, [-1], 'x'), L('- a\n\nx\n\n- b\n'), '목록 가운데서 끝내면 앞뒤로 빈 줄');
eq(shifted('> 글\n', 1, [-1], 'x'), L('> 글\n\nx\n'), '인용 밖으로');
eq(shifted('> - a\n', 1, [-1], 'x'), L('> - a\n>\n> x\n'), '인용 안 목록을 끝낸다');
eq(shifted('> - a\n', 1, [-1, -1], 'x'), L('> - a\n\nx\n'), '인용 밖까지');
eq(shifted('글\n', 1, [-1], 'x'), L('글\n\nx\n'), '보통 문단은 그대로');

// 문서 끝의 각주 정의와 본문은 서로 넘어가지 않는다
const NOTED = L('# 글\n\n가[^1]\n\n| a |\n|---|\n| 1 |\n\n```\nx\n```\n\n[^1]: 주\n\n[^2]: 둘째\n');
eq(m.moveLines(NOTED, 5, 11, 1).error, 'edge', '표와 코드를 각주 아래로 내리지 않는다');
eq(m.moveLines(NOTED, 13, 13, -1).error, 'edge', '각주를 본문으로 올리지 않는다');
eq(m.moveLines(NOTED, 15, 15, -1).lines.slice(12).join('\n'), '[^2]: 둘째\n\n[^1]: 주\n', '각주끼리는 바꾼다');

// 표에 붙여 쓴 주·자료 줄 (D227) — Markdown 은 표의 행으로 읽지만 Lectern 은 표 아래의 글로 본다
const GLUED = '| a | b |\n|---|---|\n| 1 | 2 |\n주: 잠정치\n자료: 한국은행\n\n글\n';
eq(m.noteOfRow('자료: 한국은행 (2024)'), '자료: 한국은행 (2024)', '붙여 쓴 자료 줄');
eq(m.noteOfRow('> ※ 주: a|b'), '※ 주: a|b', '인용 안, 글 속의 | 는 글이다');
eq(m.noteOfRow('| 자료: 한국은행 |  |'), '자료: 한국은행', '첫 칸에만 글을 넣은 행');
eq(m.noteOfRow('| 주: 설명 | 3 |'), null, '다른 칸에 값이 있으면 표의 행');
eq(m.noteOfRow('| 구분 | 값 |'), null, '보통 행');
eq(m.noteOfRow('합계는 아래와 같다'), null, '주·자료로 시작하지 않는 줄');
eq(m.noteTailOf(['| 1 | 2 |', '주: x', '이어 쓴 줄', '자료: y']), 1, '끝의 주·자료 줄과 이어 쓴 줄');
eq(m.noteTailOf(['| 주: x | |', '| 1 | 2 |']), -1, '뒤에 보통 행이 있으면 표의 행 그대로');
eq(m.noteTailOf(['| 1 | 2 |', '이어 쓴 줄']), -1, '주·자료 줄이 없으면 그대로');
eq(m.noteTailOf(['자료: y']), 0, '본문 행이 모두 주·자료 줄');
eq(m.tableIn(L(GLUED), m.blocksOf(L(GLUED))[0]), { head: 1, sep: 2, first: 3, last: 3, notes: 4 }, '표의 끝 행은 주·자료 줄 앞');
eq(m.tableIn(L('| a |\n|---|\n| 1 |\n'), m.blocksOf(L('| a |\n|---|\n| 1 |\n'))[0]), { head: 1, sep: 2, first: 3, last: 3, notes: 0 }, '붙여 쓴 줄이 없는 표');
eq(add(GLUED, 3, true, 'x'), { error: 'table' }, '표의 행에서는 그대로 막는다');
eq(add(GLUED, 5, true, 'x'), L('| a | b |\n|---|---|\n| 1 | 2 |\n주: 잠정치\n자료: 한국은행\n\nx\n\n글\n'), '주·자료 줄 아래의 새 줄은 그 뒤의 새 문단');
eq(add(GLUED, 4, true, 'x'), L('| a | b |\n|---|---|\n| 1 | 2 |\n주: 잠정치\n자료: 한국은행\n\nx\n\n글\n'), '— 첫 주 줄에서도 블록 뒤');
eq(add(GLUED, 4, false, 'x'), L('| a | b |\n|---|---|\n| 1 | 2 |\n\nx\n\n주: 잠정치\n자료: 한국은행\n\n글\n'), '주·자료 줄 위의 새 줄은 표와 띄운 문단');
eq(m.deleteLines(L(GLUED), 4, 4).lines, L('| a | b |\n|---|---|\n| 1 | 2 |\n자료: 한국은행\n\n글\n'), '주 줄만 지운다');
eq(m.moveLines(L(GLUED), 3, 3, 1).error, 'edge', '표의 끝 행은 주·자료 줄 아래로 내려가지 않는다');
eq(m.moveLines(L(GLUED), 5, 5, -1), { lines: L('| a | b |\n|---|---|\n| 1 | 2 |\n자료: 한국은행\n주: 잠정치\n\n글\n'), a: 4, b: 4 }, '주·자료 줄은 그 줄들 사이에서만 옮긴다 (표를 끌고 가지 않는다)');
eq(m.moveLines(L(GLUED), 4, 4, -1).error, 'edge', '— 첫 주·자료 줄은 표의 행으로 올라가지 않는다');
eq(m.moveLines(L(GLUED), 5, 5, 1).error, 'edge', '— 마지막 줄은 표를 떠나 아래 블록으로 가지 않는다');
eq(m.moveLines(L(GLUED), 4, 5, -1).error, 'edge', '— 둘을 함께 골라도 그 자리');
eq(m.moveLines(L(GLUED), 1, 5, 1).lines, L('글\n\n| a | b |\n|---|---|\n| 1 | 2 |\n주: 잠정치\n자료: 한국은행\n'), '표와 주·자료를 함께 고르면 블록째');
const DECKCELL = '---\nmarp: true\n---\n\n::: a\n**제목**\n\n| a |\n|---|\n| 1 |\n자료: 가\n:::\n\n```\n:::\n```\n';
eq(m.blankCellMarks(L(DECKCELL)), L('---\nmarp: true\n---\n\n\n**제목**\n\n| a |\n|---|\n| 1 |\n자료: 가\n\n\n```\n:::\n```\n'), '슬라이드의 칸 표시 줄만 빈 줄로 (코드 안은 그대로)');
eq(m.blankCellMarks(L('# 글\n\n:::\n')), L('# 글\n\n:::\n'), '슬라이드가 아니면 그대로');

return { n, fails };
