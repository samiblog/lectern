// 표 스타일의 표시 줄 (tablemarks.js, D267) — 표 점검과 임의의 문서. m: 모듈. tools/rules_check.mjs 가 돌린다
const { TABLE_NAMES, tableNumber, tableMark, isTableCaption, markAbove, markOf, allMark, ownCount, markText, setMark, setAll, moveLines, deleteLines, tableSpan, tableToList } = m;
let n = 0;
const fails = [];
const eq = (got, want, what) => { n += 1; if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(`${what}: ${JSON.stringify(got)} ≠ ${JSON.stringify(want)}`); };
const L = (s) => s.split('\n');
const T = '| 가 | 나 |\n|---|---|\n| 1 | 2 |';
const headOf = (lines) => lines.findIndex((s) => /\|\s*가\s*\|/.test(s)) + 1;

// 읽기
eq(tableMark('<!-- 표: 스타일 4 진한 머리행 -->'), { all: false, n: 4, lead: '' }, '번호와 이름');
eq(tableMark('<!-- 표: 스타일 10 -->')?.n, 10, '번호만');
eq(tableMark('<!--표:스타일 3-->')?.n, 3, '빈칸 없이');
eq(tableMark('<!-- 표：스타일: 3 -->')?.n, 3, '전각 쌍점과 쌍점');
eq(tableMark('<!-- 모든 표: 스타일 2 -->'), { all: true, n: 2, lead: '' }, '문서의 표 모두');
eq(tableMark('<!-- 모든표: 스타일 2 -->')?.all, true, '붙여 쓴 모든표');
eq(tableMark('<!-- table: style 4 Dark header -->'), { all: false, n: 4, lead: '' }, '영어');
eq(tableMark('<!-- All tables: style 2 -->'), { all: true, n: 2, lead: '' }, '영어의 문서 줄');
eq(tableMark('<!-- 표: 스타일 격자 -->')?.n, 6, '이름으로');
eq(tableMark('<!-- 표: 스타일 진한머리행 -->')?.n, 4, '붙여 쓴 이름');
eq(tableMark('<!-- table: style three rules -->')?.n, 2, '영어 이름');
eq(tableMark('<!-- 표: 스타일 77 -->')?.n, 0, '없는 번호는 0');
eq(tableMark('> <!-- 표: 스타일 5 -->'), { all: false, n: 5, lead: '> ' }, '인용 안');
eq(tableMark('  <!-- 표: 스타일 5 -->')?.lead, '  ', '들여 쓴 것');
for (const s of ['<!-- 표: 나중에 채움 -->', '<!-- 표 스타일 4 -->', '<!-- 표: 스타일4개 견줌 -->', '표: 스타일 4', '<!-- 도해: 스타일 4 -->', '<!-- 표: 스타일 -->', '글 <!-- 표: 스타일 4 -->', '']) eq(tableMark(s), null, `표시가 아니다: ${s}`);
eq(tableNumber('4 아무 이름'), 4, '번호가 먼저');
eq(tableNumber(''), 0, '빈 값');
eq(TABLE_NAMES.length, 10, '열 가지');
eq(new Set(TABLE_NAMES.flat()).size, 30, '이름이 겹치지 않는다');
for (let i = 1; i <= 10; i++) for (const en of [false, true]) for (const all of [false, true]) eq(tableMark(markText(i, all, en)), { all, n: i, lead: '' }, `쓴 것을 읽는다 ${i}`);
eq([isTableCaption('표 1. 가'), isTableCaption('**〈표 2〉 나**'), isTableCaption('Table 3: x'), isTableCaption('표 3 은 다음과 같다'), isTableCaption('그림 1. 가')], [true, true, true, false, false], '캡션');

// 찾기
eq(markOf(L(`<!-- 표: 스타일 4 -->\n${T}`), 2), 1, '바로 위');
eq(markOf(L(`<!-- 표: 스타일 4 -->\n\n${T}`), 3), 1, '빈 줄 건너');
eq(markOf(L(`<!-- 표: 스타일 4 -->\n\n표 1. 가\n\n${T}`), 5), 1, '캡션 위');
eq(markAbove(L(`<!-- 표: 스타일 4 -->\n\n표 1. 가\n\n${T}`), 5), 0, '캡션 위의 것은 표와 한 덩어리가 아니다');
eq(markOf(L(`<!-- 표: 스타일 4 -->\n\n글\n\n${T}`), 5), 0, '글을 건너지 않는다');
eq(markOf(L(`<!-- 모든 표: 스타일 4 -->\n${T}`), 2), 0, '문서의 줄은 그 표의 것이 아니다');
eq(allMark(L('---\na: 1\n---\n# 가\n\n<!-- 모든 표: 스타일 2 -->')), 6, '문서의 줄');
eq(allMark(L('```\n<!-- 모든 표: 스타일 2 -->\n```\n\n<!-- 모든 표: 스타일 3 -->')), 5, '코드 속의 예시는 뺀다');
eq(ownCount(L(`<!-- 표: 스타일 4 -->\n${T}\n\n<!-- 표: 스타일 5 -->\n${T}\n\n<!-- 모든 표: 스타일 2 -->\n\n\`\`\`\n<!-- 표: 스타일 1 -->\n\`\`\``)), 2, '따로 고른 표의 수');

// 쓰기
eq(setMark(L(`표 1. 가\n\n${T}`), 3, 4), { lines: L(`표 1. 가\n\n<!-- 표: 스타일 4 진한 머리행 -->\n${T}`), head: 4 }, '표 바로 위에');
eq(setMark(L(`<!-- 표: 스타일 4 -->\n${T}`), 2, 2, true).lines[0], '<!-- table: style 2 Three rules -->', '있으면 바꾼다');
eq(setMark(L(`<!-- 표: 스타일 4 -->\n\n표 1. 가\n\n${T}`), 5, 2), { lines: L(`<!-- 표: 스타일 2 세 줄 -->\n\n표 1. 가\n\n${T}`), head: 5 }, '캡션 위의 것도 그 자리에서');
eq(setMark(L(`> 글\n>\n> | 가 | 나 |\n> |---|---|\n> | 1 | 2 |`), 3, 6).lines[2], '> <!-- 표: 스타일 6 격자 -->', '강조글 안은 > 를 붙여');
eq(setMark(L(`글\n\n<!-- 표: 스타일 4 -->\n${T}`), 4, null), { lines: L(`글\n\n${T}`), head: 3 }, '지우기');
eq(setMark(L(T), 1, null), { lines: L(T), head: 1 }, '지울 것이 없으면 그대로');
eq(setAll(L(`# 가\n\n글\n\n${T}`), 5, 2), { lines: L(`# 가\n\n<!-- 모든 표: 스타일 2 세 줄 -->\n\n글\n\n${T}`), head: 7 }, '제목 아래에');
eq(setAll(L(`# 가\n글\n\n${T}`), 4, 2).lines.slice(0, 4), ['# 가', '', '<!-- 모든 표: 스타일 2 세 줄 -->', ''], '제목에 붙여 쓴 글 앞에도 빈 줄');
eq(setAll(L(`# 가\n\n<!-- 도해: 색 2 -->\n\n${T}`), 5, 2).lines.slice(2, 5), ['<!-- 도해: 색 2 -->', '<!-- 모든 표: 스타일 2 세 줄 -->', ''], '도해의 줄 아래에');
eq(setAll(L(T), 1, 2).lines.slice(0, 2), ['<!-- 모든 표: 스타일 2 세 줄 -->', ''], '제목이 없으면 맨 위에');
eq(setAll(L(`---\na: 1\n---\n\n글\n\n${T}`), 7, 2).lines.slice(0, 6), ['---', 'a: 1', '---', '', '<!-- 모든 표: 스타일 2 세 줄 -->', ''], '맨 앞 설정 아래에');
eq(setAll(L(`<!-- 모든 표: 스타일 3 -->\n\n${T}`), 3, null), { lines: L(T).length ? L(`\n${T}`) : [], head: 2 }, '문서의 줄 지우기');

// 표와 함께: 옮기기·지우기·목록으로 (lineops.js·docops.js)
const M = `<!-- 표: 스타일 4 -->\n${T}`;
const doc = L(`앞\n\n${M}\n\n뒤`);
const text = (r) => r.error ?? r.lines.join('\n');
eq(text(moveLines(doc, 4, 6, 1)), `앞\n\n뒤\n\n${M}`, '표를 아래로');
eq(text(moveLines(doc, 4, 6, -1)), `${M}\n\n앞\n\n뒤`, '표를 위로');
eq(text(moveLines(doc, 8, 8, -1)), `앞\n\n뒤\n\n${M}`, '뒤의 글을 위로 — 표시 줄과 표 사이로 들어가지 않는다');
eq(text(moveLines(doc, 1, 1, 1)), `${M}\n\n앞\n\n뒤`, '앞의 글을 아래로');
eq(text(moveLines(doc, 6, 6, -1)), 'edge', '첫 행은 머리행 위로 가지 않는다');
eq(text(deleteLines(doc, 4, 6)), '앞\n\n뒤', '표째 지우면 표시 줄도');
eq(text(deleteLines(doc, 6, 6)), `앞\n\n<!-- 표: 스타일 4 -->\n| 가 | 나 |\n|---|---|\n\n뒤`, '행만 지우면 표시 줄은 그대로');
eq(tableSpan(doc, 5), [3, 6], '표의 범위에 표시 줄도');
eq(text(tableToList(doc, 5)), '앞\n\n- 1 — 2\n\n뒤', '목록으로 바꾸면 표시 줄은 걷는다');

// 임의의 문서: 쓰면 그 번호로 읽히고, 다른 줄은 그대로이고, 지우면 처음으로
const PARTS = ['# 제목', '글이다.', '표 1. 가', '<!-- 메모 -->', '- 항목\n  - 하위', '> 인용', '```\n<!-- 표: 스타일 3 -->\n```', '<!-- 도해: 스타일 2 -->', '## 절', '표 2. 나', '<!-- 표: 스타일 9 -->'];
const problems = [];
let seed = 11;
const rand = (k) => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed % k; };
const runs = 1500;
const rest = (x) => x.filter((s) => s.trim() && !tableMark(s)).join('\n');
for (let r = 0; r < runs; r++) {
  const some = () => Array.from({ length: rand(4) }, () => PARTS[rand(PARTS.length)]);
  const page = L([...(rand(4) ? [] : ['---\n기관: 가\n---']), ...some(), T, ...some()].join(rand(5) ? '\n\n' : '\n'));
  const head = headOf(page);
  const k = 1 + rand(10);
  const en = !rand(2);
  const one = setMark(page, head, k, en);
  const all = setAll(page, head, k, en);
  const name = JSON.stringify(page);
  if (headOf(one.lines) !== one.head || tableMark(one.lines[markOf(one.lines, one.head) - 1])?.n !== k) problems.push(`표 하나 ${k}: ${name}`);
  if (headOf(all.lines) !== all.head || tableMark(all.lines[allMark(all.lines) - 1])?.n !== k) problems.push(`표 모두 ${k}: ${name}`);
  if (rest(one.lines) !== rest(page) || rest(all.lines) !== rest(page)) problems.push(`다른 줄이 바뀌었다: ${name}`);
  const back = setMark(one.lines, one.head, null);
  if (markOf(back.lines, back.head) && !markOf(page, head)) problems.push(`지웠는데 남았다: ${name}`);
  if (!markOf(page, head) && JSON.stringify(back.lines) !== name) problems.push(`넣고 지우면 그대로여야 한다: ${name} → ${JSON.stringify(back.lines)}`);
}
return { n, fails, problems, runs };
