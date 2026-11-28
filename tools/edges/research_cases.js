// researchdata.js 의 계산 점검 — 리서치 지도 (D219). rules_check.mjs 가 돌린다 (m: researchdata.js, 끝에서 {n, fails} 를 돌려준다).
const { linksOf, backlinksOf, atPaths, gapsOf, mapName } = m;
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

// 이름
eq([mapName(A), mapName(B), mapName({ path: 'a/b/지도.markdown' })], ['AI 확산과 한국 수출', '다른 지도', '지도'], '이름 — 제목, 없으면 파일 이름');

return { n, fails };
