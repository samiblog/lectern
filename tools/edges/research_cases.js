// researchdata.js 의 계산 점검 — 리서치 지도 (D219). rules_check.mjs 가 돌린다 (m: researchdata.js, 끝에서 {n, fails} 를 돌려준다).
const { linksOf, backlinksOf, atPaths, gapsOf, mapName, mapTree } = m;
let n = 0;
const fails = [];
const eq = (got, want, name) => {
  n += 1;
  if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(`${name}: ${JSON.stringify(got)} ≠ ${JSON.stringify(want)}`);
};
const L = (line, path, extra = {}) => ({ line, text: path, path, exists: true, dir: false, mtime: 10, clips: false, ...extra });

const A = { path: '리서치/수출.md', title: 'AI 확산과 한국 수출', question: 'AI 와 수출', mtime: 100, links: [
  L(8, 'data/반도체.csv'), L(9, '.lectern/clips/반도체.md', { clips: true }), L(10, 'data/반도체.csv'), L(11, 'reports/발표.md', { exists: false, mtime: null }),
  { line: 12, text: '밖', outside: true, href: '../../밖.md' }, L(13, 'data', { dir: true }), L(14, '공통/용어.md', { mtime: 200 })],
gaps: { question: false, criteria: true, links: false, missing: 1, outside: 1, newer: 1, unlinked: [20, 22], answer: false } };
const B = { path: '다른 지도.md', title: null, question: '', mtime: 50, links: [L(5, 'data/반도체.csv'), L(6, '리서치/수출.md')], gaps: { question: true, criteria: true, links: false, missing: 0, outside: 0, newer: 0, unlinked: [], answer: null } };
const C = { path: '깨진.md', error: 'too-big' };

// 연결 — 경로마다 한 번, 밖은 뺀다
eq(linksOf(A).map((l) => l.path), ['data/반도체.csv', '.lectern/clips/반도체.md', 'reports/발표.md', 'data', '공통/용어.md'], '연결 — 같은 경로는 한 번, 밖은 빼고 차례대로');
eq(linksOf(null), [], '지도가 없으면 빈 목록');
eq(atPaths(A), ['@data/반도체.csv', '@.lectern/clips/반도체.md', '@data', '@공통/용어.md'], "요청 글의 '@경로' — 있는 것만 (없는 발표는 뺀다)");
eq(atPaths({ links: [] }), [], '연결이 없으면 빈 목록');

// 거꾸로 연결 — 한 문서를 여러 지도가 (소유하지 않는다)
eq(backlinksOf([A, B, C], 'data/반도체.csv').map((b) => [b.map.path, b.line]), [['리서치/수출.md', 8], ['다른 지도.md', 5]], '한 자료를 두 지도가 — 처음 가리킨 줄');
eq(backlinksOf([A, B], '리서치/수출.md').map((b) => b.map.path), ['다른 지도.md'], '지도가 다른 지도를 가리키면 — 자신은 빼고');
eq(backlinksOf([A, B], '../../밖.md'), [], '밖의 연결은 거꾸로 연결이 아니다');
eq(backlinksOf([A], 'reports/발표.md').length, 1, '없는 파일이라도 그 경로를 가리키면 (새로 만들면 바로 이어진다)');
eq(backlinksOf(undefined, 'x.md'), [], '지도를 아직 받지 않았으면 빈 목록');

// 빈 곳 — 보일 차례
eq(gapsOf(A).map((g) => g.code), ['criteria', 'missing', 'newer', 'unlinked', 'answer', 'outside'], '빈 곳의 차례 — 평가 기준·없는 연결·바뀐 것·하위 질문·답·밖');
eq(gapsOf(A).find((g) => g.code === 'unlinked'), { code: 'unlinked', n: 2, line: 20 }, '연결 없는 하위 질문 — 개수와 첫 줄');
eq(gapsOf(B).map((g) => g.code), ['question', 'criteria', 'noanswer'], '질문 없음·평가 기준 없음·답은 아직 (절이 없으면 아직으로만)');
eq(gapsOf({ gaps: { question: false, criteria: false, links: false, missing: 0, outside: 0, newer: 0, unlinked: [], answer: true } }), [], '다 갖춘 지도는 빈 곳이 없다');
eq(gapsOf(C), [], '읽지 못한 지도는 빈 곳을 말하지 않는다');
eq(gapsOf({ gaps: { question: false, criteria: true, subq: true, links: true, missing: 0, outside: 0, newer: 0, unlinked: [], answer: false } }).map((g) => g.code),
  ['criteria', 'subq', 'links', 'answer'], '빈 지도로 시작한 틀 (D224) — 평가 기준·하위 질문·연결·답의 차례');

// 이름
eq([mapName(A), mapName(B), mapName({ path: 'a/b/지도.markdown' })], ['AI 확산과 한국 수출', '다른 지도', '지도'], '이름 — 제목, 없으면 파일 이름');

// 마인드맵의 나무 (D225) — 지도의 글에서 바로
const show = (node) => {
  const text = node.parts.map((p) => (p.path ? `<${p.text}→${p.path}${p.exists ? '' : '✗'}>` : p.text)).join('');
  const tag = [node.kind, node.gap, node.fold ? 'fold' : ''].filter(Boolean).join(' ');
  return node.children.length ? [`${tag}:${text}`, node.children.map(show)] : `${tag}:${text}`;
};
const LONG = `첫 문단은 노드 하나로 — ${'아주 긴 문단 '.repeat(12)}`;   // 여든 글자가 넘는 문단
const SRC = [
  '---', 'lectern: research', 'question: AI 와 수출', '---', '',                                     // 1~5
  '# AI 확산과 한국 수출', '', '이 지도는 머리말이다 — 나무에 넣지 않는다.', '',                        // 6~9
  '## 평가 기준', '', '- **수출액**으로 본다', '', '## 하위 질문', '',                                  // 10~15
  '- Q1 반도체 — [반도체 자료](../data/반도체.csv), ![차트](그림/차트.png)', '- Q2 다른 업종',          // 16~17
  '- Q3 환율', '  아래 줄 근거 [환율 메모](환율%20메모.md)', '  - Q3-1 *원화* 약세', '',                // 18~21
  '```mermaid', 'mindmap', '  root((그림은 넣지 않는다))', '```', '',                                  // 22~26
  '## 답', '', '## 산출물', '', LONG,   // 27~31
  '이어지는 둘째 줄은 넣지 않는다.', '', '| 표 | 는 |', '|---|---|', '', '## 기록', '', '- 2026-11-30 시작',   // 32~39
];
const TM = { path: '리서치/수출.md', title: 'AI 확산과 한국 수출', question: 'AI 와 수출', links: [
  { line: 16, text: '반도체 자료', path: 'data/반도체.csv', exists: true }, { line: 16, text: '차트', path: '리서치/그림/차트.png', exists: true },
  { line: 19, text: '환율 메모', path: '리서치/환율 메모.md', exists: false }], gaps: { unlinked: [17] } };
const tree = mapTree(TM, SRC);
eq(show(tree), ['root:AI 와 수출', [
  ['head:평가 기준', ['item:수출액으로 본다']],
  ['head:하위 질문', [
    'item:Q1 반도체 — <반도체 자료→data/반도체.csv>,',
    'item unlinked:Q2 다른 업종',
    ['item:Q3 환율 <환율 메모→리서치/환율 메모.md✗>', ['item:Q3-1 원화 약세']]]],
  'head empty:답',
  ['head:산출물', [`text:${LONG.slice(0, 79)}…`]],
  ['head fold:기록', ['item:2026-11-30 시작']]]],
'마인드맵 — 가운데 질문, 절·항목·하위 항목, 연결은 지도의 연결과 맞춤(그림은 빼고), 아래 줄의 연결은 그 항목에, 머리말·그림·표·둘째 줄은 빼고, 빈 절·연결 없는 하위 질문·접은 기록');
eq([tree.line, tree.children[1].line, tree.children[1].children[2].children[0].line], [1, 14, 20], '노드의 줄 — 누르면 지도의 그 줄로');
eq(tree.children.map((c) => !!c.sub), [false, true, false, false, false], '하위 질문 절의 표시 — 마인드맵이 좁으면 이 절만 펼쳐 둔다');
eq(mapTree({ title: 't' }, ['## Sub-questions', '- Q1', '### 하위질문', '- Q2']).children.map((c) => [c.sub, c.children.map((x) => !!x.sub)]), [[true, [false, true]]], '영어·붙여 쓴 이름도');
eq(mapTree({ path: 'x/지도.md' }, ['# 제목만'], []).parts[0].text, '지도', '질문도 제목도 없으면 파일 이름이 가운데');
eq(mapTree({ title: '제목' }, ['- [밖](https://example.com) 링크']).children[0].parts, [{ text: '밖 링크' }], '지도가 연결로 읽지 않은 링크(인터넷)는 글로');
const many = mapTree({ title: 't' }, Array.from({ length: 500 }, (_, i) => `- 항목 ${i}`));
eq([many.children.length, many.children[many.children.length - 1].parts[0].text], [400, '…'], '노드는 사백 개까지 — 나머지는 … 하나로');
eq(show(mapTree({ title: 't' }, ['## 평가 기준', '## 하위 질문', '', '```', '코드', '```'])), ['root:t', ['head empty:평가 기준', 'head:하위 질문']], '바로 다음 절이 오면 빈 절, 코드만 있어도 내용이 있는 절');

return { n, fails };
