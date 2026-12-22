// griddata.js 의 계산 점검 — 값 격자 (S6). tools/rules_check.mjs 가 돌린다 (m: studio/web/js/griddata.js, 끝에서 {n, fails} 를 돌려준다).
const { cellKey, readCell, sameValue, editText, digitsOf, showValue, parseBlock, boxOf, placeBlock, blockText, rebase, cellsToSend, statsOf, findPeriod, fillOn, renameDraft } = m;
let n = 0;
const fails = [];
const eq = (got, want, name) => {
  n += 1;
  if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(`${name}: ${JSON.stringify(got)} ≠ ${JSON.stringify(want)}`);
};

// 칸의 글 — equion/workfile/cells.py 의 parse_value 와 같은 규칙
for (const [text, value] of [['812.3', 812.3], [' 1,234.5 ', 1234.5], ['-0.5', -0.5], ['\u22123', -3], ['1e3', 1000], ['.5', 0.5], ['5.', 5], ['+7', 7], ['1,234,567', 1234567], ['0', 0]]) eq(readCell(text), { ok: true, value }, `수 ${text}`);
for (const text of ['', '  ', 'NA', 'n/a', 'NaN', '.', '#N/A', 'null']) eq(readCell(text), { ok: true, value: null }, `결측 ${text}`);
for (const text of ['abc', '871,4', '1,23', '12%', '1 234', '--3', '1e999', 'Infinity', '0x10', '2019Q4', 'ㅜㅁ']) eq(readCell(text).ok, false, `수가 아님 ${text}`);
eq([sameValue(null, undefined), sameValue(0, null), sameValue(1.5, 1.5), sameValue('Infinity', 'Infinity')], [true, false, true, true], '같은 값');
eq([editText(null), editText(857.772), editText(1e-7), editText('-Infinity')], ['', '857.772', '1e-7', '-Infinity'], '고칠 글');

// 보일 자릿수
eq([digitsOf([812.3, 857.772, null]), digitsOf([1, 2, 300]), digitsOf([0.009303140519989483, null]), digitsOf([1.123456789, 20]), digitsOf([]), digitsOf([1e-7, 0.2]), digitsOf([1e21])], [3, 0, 6, 4, 0, 6, 0], '열의 자릿수');
eq([showValue(1234.5, 3), showValue(null, 3), showValue(0, 2), showValue(-1250000, 0), showValue('-Infinity', 2), showValue(0.0000001, 4), showValue(2e16, 0)], ['1,234.500', '', '0.00', '-1,250,000', '-∞', '1.000e-7', '2.000e+16'], '보일 글');

// 붙여 넣은 표
eq(parseBlock('1\t2\r\n3\t4\r\n'), [['1', '2'], ['3', '4']], '엑셀 — 끝의 줄바꿈은 뺀다');
eq(parseBlock('812.3'), [['812.3']], '값 하나');
eq(parseBlock(''), [['']], '빈 글 — 빈칸 하나');
eq(parseBlock('1\t\n\t4'), [['1', ''], ['', '4']], '빈칸은 빈칸대로');
eq(parseBlock('"1,234"\t"a ""b"""\n"두\n줄"\t5'), [['1,234', 'a "b"'], ['두\n줄', '5']], '따옴표로 싼 칸');
eq(parseBlock('5" 관\t"열린\n2'), [['5" 관', '"열린'], ['2']], '따옴표가 닫히지 않으면 보통 글');
eq(parseBlock('1\n\n3'), [['1'], [''], ['3']], '가운데 빈 줄은 빈칸');

const one = (r, c, r2 = r, c2 = c) => ({ r, c, r2, c2 });
eq(boxOf(one(5, 3, 2, 1)), { top: 2, bottom: 5, left: 1, right: 3 }, '거꾸로 고른 범위');
eq(placeBlock([['1', '2'], ['3', '4']], one(1, 1), 10, 5), { cells: [{ row: 1, col: 1, text: '1' }, { row: 1, col: 2, text: '2' }, { row: 2, col: 1, text: '3' }, { row: 2, col: 2, text: '4' }], outside: 0, sel: one(1, 1, 2, 2) }, '왼쪽 위부터');
eq(placeBlock([['0']], one(2, 0, 4, 0), 10, 5).cells.map((x) => [x.row, x.text]), [[2, '0'], [3, '0'], [4, '0']], '값 하나는 범위를 채운다');
eq(placeBlock([['1'], ['2']], one(0, 0, 3, 0), 10, 5).cells.map((x) => x.text), ['1', '2', '1', '2'], '배수면 되풀이');
eq(placeBlock([['1'], ['2']], one(0, 0, 2, 0), 10, 5).cells.map((x) => x.row), [0, 1], '배수가 아니면 그 크기로');
eq(placeBlock([['1', '2', '3'], ['4', '5', '']], one(9, 3), 10, 5), { cells: [{ row: 9, col: 3, text: '1' }, { row: 9, col: 4, text: '2' }], outside: 3, sel: one(9, 3, 9, 4) }, '격자 밖은 센다 — 빈칸은 세지 않는다');
eq(placeBlock([['1', '2'], ['3']], one(0, 0), 5, 5).cells.length, 3, '줄마다 칸 수가 달라도');
eq(parseBlock(blockText([['1', ''], ['3', '4']])), [['1', ''], ['3', '4']], '복사한 것을 붙이면 그대로');

// 고치던 칸을 새 값에 맞추기
const cell = (name, period, col, row, old, value, more = {}) => [cellKey(name, period), { name, period, col, row, old, text: String(value ?? ''), value, ok: true, ...more }];
const now = { periods: ['2019Q3', '2019Q4', '2020Q1'], cols: [{ name: 'G', editable: true, values: [1, 2, null] }, { name: 'CP', editable: true, values: [10, 20, 30] }, { name: 'R', editable: false, values: [0, 0, 0] }] };
let r = rebase(new Map([cell('CP', '2019Q4', 0, 1, 20, 21), cell('CP', '2020Q1', 0, 2, 29, 31), cell('G', '2019Q3', 1, 0, 0, 1), cell('R', '2019Q3', 2, 0, 0, 5), cell('X', '2019Q3', 3, 0, 0, 5), cell('G', '2030Q1', 1, 9, null, 5)]), now);
eq([...r.draft.values()].map((x) => [x.name, x.period, x.col, x.old, x.value, !!x.clash]), [['CP', '2019Q4', 1, 20, 21, false], ['CP', '2020Q1', 1, 30, 31, true]], '그대로 · 달라짐 — 열의 자리도 맞춘다');
eq([r.clash.length, r.lost.map((x) => `${x.name} ${x.period}`)], [1, ['R 2019Q3', 'X 2019Q3', 'G 2030Q1']], '갈 곳이 없는 칸');
r = rebase(r.draft, now);
eq([r.clash.length, [...r.draft.values()].map((x) => !!x.clash)], [0, [false, true]], '한 번 표시한 것은 남고 다시 세지 않는다');
eq(rebase(new Map([cell('G', '2020Q1', 0, 2, null, null, { text: 'abc', ok: false })]), now).draft.size, 1, '틀린 글은 결측과 같아 보여도 남는다');
eq(cellsToSend(new Map([cell('B', 'p2', 1, 2, 0, 1), cell('A', 'p9', 0, 9, 0, 1), cell('B', 'p1', 1, 1, 0, 1)])).map((x) => x.name + x.period), ['Ap9', 'Bp1', 'Bp2'], '열 차례 · 기간 차례');
eq(statsOf([1, 2, null, 'Infinity']), { n: 4, count: 2, sum: 3, mean: 1.5 }, '고른 칸의 통계');
eq(statsOf([null]).mean, null, '수가 없으면 평균도 없다');

// 기간 찾기
const q = ['2018Q4', '2019Q1', '2019Q4', '2020Q1'];
eq(['2019', '2019q4', '2019-4', '2019.4', ' 2020 Q1 ', '2021', 'Q4', ''].map((x) => findPeriod(q, x)), [1, 2, 2, 2, 3, -1, -1, -1], '분기');
eq(['2019-12', '2019M1', '201901', '2019.01'].map((x) => findPeriod(['2019M1', '2019M12'], x)), [1, 0, 0, 0], '달');
eq(findPeriod(['2019', '2020'], '2020'), 1, '해');

// 채우기 (S14)
eq([fillOn([5], 3), fillOn([1, 2, 3], 2), fillOn([0.1, 0.2], 2), fillOn([10, 8], 2)], [[5, 5, 5], [4, 5], [0.3, 0.4], [6, 4]], '하나면 같은 값, 간격이 같으면 이어서');
eq([fillOn([1, 2, 4], 4), fillOn([1, null], 3), fillOn(['Infinity', 2], 2), fillOn([7, 7, 7], 2)], [[1, 2, 4, 1], [1, null, 1], ['Infinity', 2], [7, 7]], '간격이 다르거나 빈 칸이 섞이면 되풀이');
eq([fillOn([3, 5], 2, 'same'), fillOn([3, 5], 2, 'step'), fillOn([100, 110], 2, 'rate')], [[5, 5], [7, 9], [121, 133.1]], '고른 방법으로');
eq([fillOn([5], 2, 'step'), fillOn([null, 5], 2, 'rate'), fillOn([0, 5], 2, 'rate'), fillOn([-1, 5], 2, 'rate'), fillOn([], 2), fillOn([1], 0)], [null, null, null, null, null, null], '이을 수 없는 것');
eq([fillOn([1e9, 1e9 + 1], 1), fillOn([1.1, 1.2, 1.3], 1), fillOn([0, 0], 1, 'step')], [[1000000002], [1.4], [0]], '끝자리의 오차');
const moved = renameDraft(new Map([['x', { name: 'CP', period: '2020Q1', value: 1 }], ['y', { name: 'Y', period: '2020Q1', value: 2 }]]), [['CP', 'CONS']]);
eq([[...moved.keys()], [...moved.values()].map((c) => c.name)], [[cellKey('CONS', '2020Q1'), cellKey('Y', '2020Q1')], ['CONS', 'Y']], '적던 칸을 새 이름으로');
return { n, fails };
