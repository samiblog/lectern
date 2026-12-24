// sourcedata.js 의 계산 점검 (S5) — tools/rules_check.mjs 가 돌린다. m: sourcedata.js, core: {captionAt, SOURCE} (코어와 같은 줄을 캡션·자료로 읽는지)
const { exhibitsIn, titleOf, sumOf, capOf, hashOf, markText, parseMark, withSources, sourcesIn, judge, renew, renewAll, edited, namesIn, bareView, findFile, hasMarks, linksOf, cellsChanged, unlink, levelAt, oldNumbers, oldIn, dropGaps, placeOf, swapOld } = m;
let n = 0;
const fails = [];
const eq = (got, want, name) => {
  n += 1;
  if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(`${name}: ${JSON.stringify(got)} ≠ ${JSON.stringify(want)}`);
};
const L = (s) => s.split('\n');

const RESULT = (a, b, sample = '1980Q1~2024Q4') => `# eq_c — 소비.equion

OLS 추정.

## 계수

표 1. 계수 추정값

| 계수 | 추정값 |
|---|---|
| const | ${a} |
| dlog(Y) | 0.9067 |

## 통계

표 2. 적합 통계

| R² | DW |
|---|---|
| 0.7731 | 2.3169 |

## 흐름

그림 1. Y(표본 ${sample})

\`\`\`vega-lite
{"data": {"values": [{"값": ${b}}]}}
\`\`\`
`;

// 표·차트 찾기
const r1 = L(RESULT('0.0012', 1));
const ex1 = exhibitsIn(r1);
eq(ex1.map((x) => [x.kind, x.title, r1[x.a].slice(0, 6), r1[x.caption].slice(0, 4)]), [['table', '계수 추정값', '| 계수 |', '표 1.'], ['table', '적합 통계', '| R² |', '표 2.'], ['chart', 'Y(표본 1980Q1~2024Q4)', '```veg', '그림 1']], '표 둘과 차트 하나');
eq(exhibitsIn(L('| 글 | 만 |\n\n```text\n| a | b |\n|---|---|\n```\n\n글 | 글')), [], '구분 줄이 없는 줄·코드 안의 표는 아니다');
eq(exhibitsIn(L('표 1. 가\n\n<!-- 표: 스타일 4 -->\n| a |\n|---|\n| 1 |\n\n자료: 나')).map((x) => [x.a, x.caption, x.title, x.end]), [[3, 0, '가', 7]], '표 스타일 줄 위의 캡션 — 몸체는 표부터');
eq(exhibitsIn(L('| a |\n|---|\n| 1 |\n주: 잠정치\n자료: 한국은행\n\n끝')).map((x) => [x.caption, x.notes, x.end]), [[-1, [3, 4], 4]], '캡션이 없는 표와 붙여 쓴 주·자료');
eq(exhibitsIn(L('| a |\n|---|\n| 1 |\n\n주: 잠정치\n\n자료: 한국은행\n\n\n\n주: 먼 글')).map((x) => x.notes), [[4, 6]], '빈 줄 하나씩 띄운 주·자료까지');
eq(exhibitsIn(L('```vega-lite\n{"a": 1}')), [], '닫지 않은 울타리');
for (const s of ['표 1. 계수', '**그림 2.** 흐름', '<표 3> 값', 'Table 4: Growth', 'Figure 12. X', '표 2-1. 가', '표 2.1 나', '표를 본다', '박스 1. 다', '그림 3 라']) {
  const c = core.captionAt(s);
  eq(titleOf(s), c && c.word !== '박스' ? c.title : null, `코어와 같은 캡션: ${s}`);
}
for (const s of ['자료: 가', '출처 : 나', '(주) : 다', 'Source: x', '※ 주: 라', '자료를 본다', '| 자료: |']) {
  eq(exhibitsIn(L(`| a |\n|---|\n| 1 |\n\n${s}`))[0].notes.length === 1, core.SOURCE.test(s) && !s.startsWith('|'), `코어와 같은 자료 줄: ${s}`);
}

// 지문 — 모양은 보지 않고 값은 본다
const T = (s) => { const l = L(s); return sumOf(l, exhibitsIn(l)[0]); };
eq(T('| a | b |\n|---|---|\n| 1 | 2 |') === T('|a|b|\n|:--|--:|\n|  1 |2|'), true, '빈칸과 맞춤 줄은 같다');
eq(T('| a | b |\n|---|---|\n| 1 | 2 |') === T('| a | b |\n|---|---|\n| 1 | 3 |'), false, '값이 다르면 다르다');
eq(T('| a | b |\n|---|---|\n| 1 | 2 |') === T('| a | b |\n|---|---|\n| 12 | |'), false, '칸의 경계도 본다');
eq(T('```vega-lite\n{"a": 1}\n```') === T('```vega-lite\n// 스타일: 3 · 색: 2\n{"a": 1}\n```'), true, '차트의 표시 줄은 같다');
eq([hashOf(''), hashOf('a'), hashOf('소비')].map((h) => /^[0-9a-f]{8}$/.test(h)), [true, true, true], '지문의 꼴');

// 주석
const M = { path: '내 자료/소비 "가".equion', view: 'series Y CP --last 8 <&>', item: 2, rev: 14, sum: '1f3a9c02', cap: '77ab01cd' };
eq(parseMark(`자료: 가 ${markText(M)}`), M, '주석을 쓰고 읽는다');
eq(/^<!--(?:(?!--).)*-->$/.test(markText(M)), true, "주석 안에 '--' 가 없다");
eq([parseMark('자료: 가'), parseMark('자료: 가 <!-- equion path="a" -->'), parseMark(markText(M).replace('item=2', 'item=0'))], [null, null, null], '꼴이 다르면 잇지 않는다');
eq([hasMarks(['가', `자료 ${markText(M)}`]), hasMarks(['<!-- box -->'])], [true, false], '있을 것 같은지');

// 보내기
const FROM = { text: '자료: 소비.equion · eq_c · 고친 차례 4', path: '소비.equion', links: [1, 2, 3].map((item) => ({ view: 'show eq_c', item })), rev: 4 };
const doc1 = L(withSources(RESULT('0.0012', 1), FROM));
const s1 = sourcesIn(doc1);
eq(s1.map((s) => [s.item, s.rev, s.view, s.title, edited(s)]), [[1, 4, 'show eq_c', '계수 추정값', false], [2, 4, 'show eq_c', '적합 통계', false], [3, 4, 'show eq_c', 'Y(표본 1980Q1~2024Q4)', false]], '표·차트마다 한 줄');
eq(doc1[s1[0].line - 2], '', '표와 자료 줄 사이에 빈 줄');
eq(doc1[s1[0].line], '', '자료 줄 다음에 빈 줄');
eq(doc1.filter((s) => s.startsWith('자료:')).length, 3, '세 줄');
eq(doc1.slice(s1[0].from - 1, s1[0].to)[0], '표 1. 계수 추정값', '캡션부터');
eq(withSources('글만 있다', FROM), '글만 있다', '표가 없으면 그대로');
eq(withSources(RESULT('1', 1), { text: '자료: 소비.equion' }).includes('<!--'), false, '이을 수 없는 결과는 글만');
const one = L(withSources(RESULT('0.0012', 1), FROM, 1));
eq([one[0], one.length, sourcesIn(one)[0].item], ['표 2. 적합 통계', 7, 2], '하나만 — 캡션부터 자료 줄까지, 순번은 그 보기의 것');
const noted = L(withSources('표 1. 가\n\n| a |\n|---|\n| 1 |\n\n주: 잠정치\n\n끝', FROM));
eq(noted.slice(6, 9).map((s) => s.slice(0, 3)), ['주: ', '자료:', ''], '주가 있으면 그 아래에');

// 견주기
const now = (md, stale = false) => { const lines = L(md); return { lines, list: exhibitsIn(lines), stale }; };
eq(s1.map((s) => judge(s, now(RESULT('0.0012', 1)))), ['ok', 'ok', 'ok'], '그대로');
eq(s1.map((s) => judge(s, now(RESULT('0.0099', 1)))), ['changed', 'ok', 'ok'], '바뀐 표만 낡음');
eq(s1.map((s) => judge(s, now(RESULT('0.0012', 7)))), ['ok', 'ok', 'changed'], '차트의 값');
eq(judge(s1[2], now(RESULT('0.0012', 1, '1990Q1~2024Q4'))), 'changed', '캡션에 든 표본 기간');
eq(s1.map((s) => judge(s, now(RESULT('0.0012', 1), true))), ['stale', 'stale', 'stale'], '분석의 결과 자체가 낡음');
eq(judge(s1[2], now('표 1. 가\n\n| a |\n|---|\n| 1 |')), 'gone', '그 표가 없다');
eq(judge(s1[0], now('```vega-lite\n{}\n```')), 'gone', '종류가 다르다');
const mine = doc1.map((s) => s.replace('표 1. 계수 추정값', '표 7. 소비함수의 계수').replace('| 0.0012 |', '| 0.0099 |').replace('자료: 소비.equion · eq_c · 고친 차례 4', '자료: 한국은행, 저자 추정'));
const s2 = sourcesIn(mine);
eq([s2.length, edited(s2[0]), judge(s2[0], now(RESULT('0.0099', 1)))], [3, true, 'ok'], '손으로 지금 값으로 고쳐 두었으면 낡지 않다');
eq(judge(s2[0], now(RESULT('0.0012', 1))), 'ok', '분석이 그대로면 손으로 고친 표도 낡지 않다');
eq(judge(s2[0], now(RESULT('0.5000', 1))), 'changed', '둘 다 다르면 낡음');

// 다시 보내기
const fresh = now(RESULT('0.0099', 7, '1990Q1~2024Q4'));
const plan = renewAll(doc1, s1.map((src) => ({ src, now: fresh, rev: 7 })));
const doc2 = [...doc1.slice(0, plan.start - 1), ...plan.after, ...doc1.slice(plan.start - 1 + plan.before.length)];
eq(doc2.join('\n'), withSources(RESULT('0.0099', 7, '1990Q1~2024Q4'), { ...FROM, text: '자료: 소비.equion · eq_c · 고친 차례 7', rev: 7 }), '모두 바꾸면 새로 보낸 것과 같다');
eq(sourcesIn(doc2).map((s) => [judge(s, fresh), edited(s), s.rev]), [['ok', false, 7], ['ok', false, 7], ['ok', false, 7]], '바꾼 뒤에는 그대로');
const styled = L(doc1.join('\n').replace('표 1. 계수 추정값', '표 3. 소비함수의 계수').replace('|---|---|\n| const', '|:---|---:|\n| const').replace('```vega-lite\n', '```vega-lite\n// 스타일: 3\n').replace('자료: 소비.equion · eq_c · 고친 차례 4', '자료: 저자 추정'));
const s3 = sourcesIn(styled);
eq(s3.map(edited), [false, false, false], '캡션·맞춤·색은 값을 고친 것이 아니다');
eq(renew(styled, s3[0], fresh, 7).slice(0, 5), ['표 3. 소비함수의 계수', '', '| 계수 | 추정값 |', '|:---|---:|', '| const | 0.0099 |'], '사람이 고친 캡션과 열 맞춤은 둔다');
eq(renew(styled, s3[0], fresh, 7).at(-1).startsWith('자료: 저자 추정 <!-- equion'), true, '사람이 고친 자료 글은 둔다');
eq(renew(styled, s3[2], fresh, 7).slice(0, 5), ['그림 1. Y(표본 1990Q1~2024Q4)', '', '```vega-lite', '// 스타일: 3', '{"data": {"values": [{"값": 7}]}}'], '차트의 표시 줄은 두고 캡션의 기간은 새로');
const wide = now('표 1. 계수\n\n| 계수 | 추정값 | 표준오차 |\n|---|---|---|\n| const | 2 | 3 |');
eq(renew(styled, s3[0], wide, 8)[3], '|---|---|---|', '열 수가 달라지면 새 맞춤 줄');
const part2 = renewAll(doc1, [{ src: s1[1], now: fresh, rev: 7 }]);
eq([part2.start, part2.before.length], [s1[1].from, s1[1].to - s1[1].from + 1], '하나면 그 줄만');

// 보인 결과를 어느 보기에 이을지
const view = (name, md) => ({ view: name, now: now(md) });
eq(linksOf(RESULT('1', 1), [view('show eq_c', RESULT('1', 1))]), [1, 2, 3].map((item) => ({ view: 'show eq_c', item })), '같은 보기');
eq(linksOf('표 1. 적합 통계\n\n| R² | DW |\n|---|---|\n| 0.7731 | 2.3169 |', [view('show eq_c', RESULT('1', 1))]), [{ view: 'show eq_c', item: 2 }], '다른 순번에 있는 같은 표');
eq(linksOf(RESULT('1', 1), [view('show Y', '글'), view('show eq_c', RESULT('2', 1))]), [null, { view: 'show eq_c', item: 2 }, { view: 'show eq_c', item: 3 }], '같은 표가 없으면 잇지 않는다');
eq(linksOf(RESULT('1', 1), [view('show eq_c', RESULT('2', 1))], true)[0], { view: 'show eq_c', item: 1 }, '바로 그 보기의 결과인데 그사이 바뀌었으면 잇는다');
eq(linksOf('글만', [view('show', '글')]), [], '표가 없는 결과');
eq(sourcesIn(L(withSources(RESULT('1', 1), { ...FROM, links: [null, { view: 'show eq_c', item: 2 }, null] }))).map((s) => s.item), [2], '이은 것만 이어진다');
eq(cellsChanged(doc1, s1[0], fresh), { cells: [{ was: '0.0012', now: '0.0099', at: 'const · 추정값' }], shape: false }, '달라진 칸');
eq(cellsChanged(doc1, s1[0], now('표 1. 계수 추정값\n\n| 계수 | p값 | 추정값 |\n|---|---|---|\n| const | 0.1 | 0.0012 |\n| dlog(I) | 0.2 | 0.3 |\n| dlog(Y) | 0.0 | 0.8123 |')),
  { cells: [{ was: '0.9067', now: '0.8123', at: 'dlog(Y) · 추정값' }], shape: true }, '행과 열이 늘어도 이름이 같은 칸끼리');
eq(cellsChanged(doc1, s1[0], now('| 계수 | 계수 |\n|---|---|\n| const | 0.1 |')), null, '이름이 겹치면 짝짓지 않는다');
eq([cellsChanged(doc1, s1[0], now('표 1. 계수 추정값\n\n| a | b | c |\n|---|---|---|\n| 1 | 2 | 3 |')), cellsChanged(doc1, s1[2], fresh)], [{ cells: [], shape: true }, null], '같은 이름이 없는 표 · 차트');
eq(unlink(doc1[s1[0].line - 1]), '자료: 소비.equion · eq_c · 고친 차례 4', '연결 끊기 — 글은 남는다');

// 글에 남은 옛 값
const nums = (...a) => oldNumbers(a.map(([was, now]) => ({ was, now }))).map((x) => `${x.was}>${x.now}`);
eq(nums(['0.9067', '0.9312']), ['0.9067>0.9312', '0.907>0.931', '0.91>0.93'], '반올림한 값도');
eq(nums(['0.9067', '0.9071']), ['0.9067>0.9071'], '반올림해서 같으면 글이 아직 맞다');
eq(nums(['0.0012', '0.0099'], ['12', '15'], ['1,234', '1,240'], ['dlog(Y)', '0.5'], ['4.7e-04', '1'], ['0.5', '']), ['0.0012>0.0099', '1234>1240'], '흔한 수 · 글 · 지수 · 빈 칸은 빼고');
const body = ['계수는 0.91 이고 정확히는 0.9067 이다. 표본은 1,234개, 10.91 은 아니다.', '', ...one, '', '```', '0.91', '```', '', '0.9067.'];
eq(oldIn(body, [{ was: '0.91', now: '0.93', cell: '0.9101' }, { was: '0.9067', now: '0.9312', cell: '0.90671' }, { was: '1234', now: '1240', cell: '1234' }, { was: '0.7731', now: '0.8', cell: '0.7731' }]),
  [{ line: 1, was: '0.91', now: '0.93' }, { line: 1, was: '0.9067', now: '0.9312' }, { line: 1, was: '1234', now: '1240' }, { line: body.length, was: '0.9067', now: '0.9312' }], '글의 줄만 — 코드와 이어진 표는 빼고');
eq(oldIn(['적합도는 0.7731, 줄여서 0.77 이다.', '', ...one], [{ was: '0.7731', now: '0.8015', cell: '0.7731' }, { was: '0.77', now: '0.80', cell: '0.7731' }]), [], '되돌려서 표에 그 값이 있으면 옛 값도, 그것을 줄여 쓴 것도 아니다');

// 결과의 제목이 될 단계
const nest = L(`# 보고서\n\n## 추정\n\n글\n\n### eq_c\n\n#### 계수\n\n${one.join('\n')}\n\n글\n\n### 내 절\n\n글\n\n\`\`\`sh\n# 주석\n\`\`\`\n\n끝`);
const at = (s) => nest.indexOf(s) + 1;
eq([levelAt([], 0), levelAt(nest, at('## 추정') + 2), levelAt(nest, at('#### 계수') + 10), levelAt(nest, nest.length)], [2, 3, 3, 4], '그 절 아래 — 보낸 결과 다음이면 나란히, 코드 안의 # 은 제목이 아니다');
eq(levelAt(L(`# 보고서\n\n## 추정\n\n${one.join('\n')}\n`), 99), 3, '절에 표 하나만 보냈으면 그 절 아래');

// 보기 명령과 파일
eq([bareView('equion 소비.equion show eq_c'), bareView("equion '내 자료/소비.equion' an diag eq_c"), bareView('show Y'), bareView('equion 소비.equion show')], ['show eq_c', 'an diag eq_c', 'show Y', 'show'], '파일 이름을 뺀다');
eq(namesIn('an granger Y CP Y --lags 4', new Set(['Y', 'CP', 'an'])), ['Y', 'CP'], '파일에 있는 이름만 한 번씩');
eq(findFile('분석/소비.equion', ['분석/소비.equion', '소비.equion']), '분석/소비.equion', '그대로 있으면 그것');
eq(findFile('분석/소비.equion', ['과제/분석/소비.equion', '소비.equion', '옛/소비.equion']), '', '둘 넘게 비슷하면 고르지 않는다');
eq(findFile('분석/소비.equion', ['과제/분석/소비.equion', '옛/소비.equion']), '과제/분석/소비.equion', '위 폴더를 프로젝트로 열었을 때');
eq([findFile('분석/소비.equion', ['자료/소비.equion', 'x.equion']), findFile('분석/소비.equion', ['x.equion'])], ['자료/소비.equion', ''], '옮긴 파일은 이름으로 — 하나뿐일 때만');

// 끌어다 놓을 자리 (S13) — 줄은 0부터, 블록은 화면에서 잰 것 (줄은 1부터)
{
  const doc = L('# 제목\n\n가\n\n표 1. 있던 표\n\n| a |\n|---|\n| 1 |\n\n자료: 곳\n\n- 하나\n- 둘\n\n## 절\n');
  const spans = [[1, 1], [3, 3], [5, 5], [7, 9], [11, 11], [13, 15], [16, 16]];
  const blocks = spans.map(([a, b], i) => ({ a, b, top: i * 100, bottom: i * 100 + 60, left: 0, width: 500 }));
  eq(dropGaps(doc, blocks).map((g) => g.at), [1, 3, 11, 14, 16], '제목 위 · 캡션과 표 사이 · 표와 자료 사이는 없다, 목록의 뒤 빈 줄은 뺀다');
  eq(dropGaps(doc, blocks).map((g) => g.y), [80, 180, 480, 580, 664], '줄은 블록 사이 가운데, 맨 끝은 조금 아래');
  eq(dropGaps(L('가\n\n나'), [{ a: 1, b: 1, top: 10, bottom: 20, left: 5, width: 9 }, { a: 3, b: 3, top: 40, bottom: 50, left: 5, width: 9 }]).map((g) => [g.at, g.y]), [[0, 6], [1, 30], [3, 54]], '제목이 없는 문서는 맨 위에도');
  eq(dropGaps([], []), [], '빈 문서');
}

eq([swapOld('탄력성은 0.91이고, 0.911 과 10.91 은 아니다', '0.91', '0.93'), swapOld('수출 1,234.5억 (1234.5)', '1234.5', '12345.6'), swapOld('-0.35에서 0.35로', '-0.35', '-0.31')],
  ['탄력성은 0.93이고, 0.911 과 10.91 은 아니다', '수출 12,345.6억 (12345.6)', '-0.31에서 0.35로'], '글 속의 옛 값 바꾸기 — 그 수만, 쉼표는 있던 대로');
// 이름에 빈칸이 있는 작업 파일 — equion 은 따옴표 없이 준다 (사람 시나리오 141 에서 고친 것)
eq([bareView('equion 거시 자료.equion show cons'), bareView('equion 내 자료/거시 자료.equion an diag eq_c'), bareView('equion a.equion.bak.equion show'), bareView('equion 소비.EQUION show Y'), bareView('equion "거시 자료.equion" show Y')],
  ['show cons', 'an diag eq_c', 'show', 'show Y', 'show Y'], '빈칸이 있는 이름');
// 결과에 표가 하나 더 생기면 순번이 밀린다 (사람 시나리오 141c 에서 고친 것)
{
  const T = (title, head, v) => `표 1. ${title}\n\n| ${head.join(' | ')} |\n|---|---|\n| ${v} | 1 |\n`;
  const at = (md) => { const lines = L(md); return { lines, list: exhibitsIn(lines) }; };
  const diff = T('값이 다른 시리즈', ['시리즈', '기간'], 'G');
  const only = T('한쪽에만 있는 것', ['종류', '이름'], '시리즈');
  const doc = L(withSources(diff, { text: '자료: 가.equion', path: '가.equion', rev: 1, links: [{ view: 'compare 나.equion', item: 1 }] }));
  const [src] = sourcesIn(doc);
  const both = at(`${only}\n${T('값이 다른 시리즈', ['시리즈', '기간'], 'CP')}`);
  eq([placeOf(src, at(diff)), placeOf(src, both), judge(src, both)], [0, 1, 'changed'], '제목이 같은 표를 찾는다');
  const done = renew(doc, src, both, 2);
  eq([done.some((s) => s.startsWith('| CP')), done.some((s) => s.includes('한쪽에만')), sourcesIn(done)[0].item], [true, false, 2], '— 그 표로 바꾸고 새 순번을 적는다');
  eq(judge(src, at(only)), 'gone', '그 표가 없어졌으면 순번이 맞는 다른 표로 바꾸지 않는다');
  eq(judge(src, at(T('값이 다른 시리즈 — 2025Q1', ['시리즈', '기간'], 'G'))), 'changed', '제목만 달라진 것은 그 표다');
  eq(placeOf(src, at(`${only}\n${diff}\n${diff}`)), -1, '같은 제목이 여럿이고 순번이 밀렸으면 짐작하지 않는다');
}
return { n, fails };
