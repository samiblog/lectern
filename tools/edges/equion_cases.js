// equiondata.js 의 계산 점검 — Equion 화면 (D249). rules_check.mjs 가 돌린다 (m: equiondata.js, 끝에서 {n, fails} 를 돌려준다).
const { splitWords, splitLines, fieldShape, nameLists, buildRequest, cleanEquionPath, demoteHeadings, V2_UI, groupSections, parseDo, fillPrompt, foldersOf, acceptsFile,
  joinNames, splitNames, filterSections, rangeNames, aliveNames, splitVerbs, replaceRange, restGhost, wantsList, helpTopic } = m;
let n = 0;
const fails = [];
const eq = (got, want, name) => {
  n += 1;
  if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(`${name}: ${JSON.stringify(got)} ≠ ${JSON.stringify(want)}`);
};

// 여럿을 받는 칸
eq(splitWords('CP Y  I'), ['CP', 'Y', 'I'], '빈칸으로');
eq(splitWords('dlog(CP) c dlog(Y(-1))'), ['dlog(CP)', 'c', 'dlog(Y(-1))'], '괄호 안은 그대로');
eq(splitWords('d(x, 1) Y'), ['d(x, 1)', 'Y'], '괄호 안의 빈칸은 나누지 않는다');
eq(splitWords('"Y = C + I" X'), ['Y = C + I', 'X'], '따옴표 안은 하나');
eq(splitWords('  '), [], '빈 글');
eq(splitWords(null), [], 'null');
eq(splitLines('Y = C + I\n\n  M = X\r\n'), ['Y = C + I', 'M = X'], '줄마다');

// 칸 모양
eq(fieldShape({ kind: 'series', nargs: '+' }), { input: 'text', list: 'series', many: true }, '시리즈 여럿');
eq(fieldShape({ kind: 'model' }), { input: 'text', list: 'models', many: false }, '모형');
eq(fieldShape({ kind: 'text' }), { input: 'textarea', list: '', many: false }, '글');
eq(fieldShape({ type: 'bool' }).input, 'check', '체크');
eq(fieldShape({ type: 'choice', choices: ['ls', 'tsls'] }).input, 'select', '고르기');
eq(fieldShape({ type: 'int' }).input, 'number', '수');
eq(fieldShape({ type: 'list' }), { input: 'textarea', list: '', many: true }, '여러 줄');
eq(fieldShape({ kind: 'analysis' }).input, 'select', '분석');
eq(fieldShape({ kind: 'period' }), { input: 'text', list: '', many: false }, '기간');
eq(fieldShape({ kind: 'equation' }), { input: 'text', list: '', many: false }, '추정식의 글 — 이름 후보 없음');
eq(fieldShape({ kind: 'object' }).list, 'objects', '객체 이름');

// 이름 후보
const outline = { series: [{ name: 'Y' }, { name: 'CP' }], objects: [{ name: 'eq_cp', kind: 'equation' }, { name: 'nara', kind: 'model' }, { name: 'judge', kind: 'text' }] };
eq(nameLists(outline), { series: ['Y', 'CP'], objects: ['eq_cp', 'nara', 'judge'], equations: ['eq_cp'], models: ['nara'], names: ['Y', 'CP', 'eq_cp', 'nara', 'judge'] }, '후보');
eq(nameLists(null).names, [], '개요 없음');

// 폼 → 요청
const est = { name: 'est', args: [{ name: 'name', nargs: null }, { name: 'spec', nargs: null }],
  options: [{ name: 'method', type: 'choice', default: null }, { name: 'cov', type: 'choice', default: 'ordinary' }, { name: 'lags', type: 'int', default: 4 }] };
eq(buildRequest(est, { 'a:name': ' eq_cp ', 'a:spec': 'dlog(CP) c dlog(Y)', 'o:method': '', 'o:cov': 'ordinary', 'o:lags': '4' }),
  { args: { name: 'eq_cp', spec: 'dlog(CP) c dlog(Y)' }, opts: {}, missing: [] }, '기본값과 같은 선택지는 보내지 않는다');
eq(buildRequest(est, { 'a:name': 'q', 'a:spec': 'Y c', 'o:cov': 'hac', 'o:lags': '8' }).opts, { cov: 'hac', lags: 8 }, '바꾼 선택지');
eq(buildRequest(est, { 'a:name': '', 'a:spec': 'Y c' }).missing, ['name'], '빠진 인자');
const show = { name: 'show', args: [{ name: 'target', nargs: '?' }], options: [] };
eq(buildRequest(show, {}), { args: {}, opts: {}, missing: [] }, '없어도 되는 인자');
const model = { name: 'model', args: [{ name: 'name', nargs: null }],
  options: [{ name: 'add', type: 'list' }, { name: 'identity', type: 'list' }, { name: 'append', type: 'bool', default: false }] };
eq(buildRequest(model, { 'a:name': 'nara', 'o:add': 'eq_cp\neq_i', 'o:identity': 'Y = CP + I + G\n', 'o:append': true }).opts,
  { add: ['eq_cp', 'eq_i'], identity: ['Y = CP + I + G'], append: true }, '여러 줄 · 체크');
eq(buildRequest(model, { 'a:name': 'nara', 'o:append': false }).opts, {}, '꺼진 체크는 보내지 않는다');
const an = { name: 'an', args: [{ name: 'analysis', nargs: null }, { name: 'target', nargs: '+' }],
  options: [{ name: 'smpl', type: 'str' }, { name: 'keep', type: 'str' }, { name: 'options', type: 'dict' }] };
const ur = { name: 'unitroot', options: [{ name: 'test', type: 'choice', default: 'adf' }, { name: 'lags', type: 'int', default: null }] };
eq(buildRequest(an, { 'a:analysis': 'unitroot', 'a:target': 'Y dlog(Y)', 'o:smpl': '1990Q1:last', 'x:test': 'kpss', 'x:lags': '' }, ur),
  { args: { analysis: 'unitroot', target: ['Y', 'dlog(Y)'] }, opts: { smpl: '1990Q1:last', options: { test: 'kpss' } }, missing: [] }, '분석의 선택지는 options 로');
eq(buildRequest(an, { 'a:analysis': 'unitroot', 'a:target': 'Y', 'x:test': 'adf' }, ur).opts, {}, '분석의 기본값은 보내지 않는다');
eq(buildRequest(est, { 'a:name': 'q', 'a:spec': 'Y c', 'o:lags': 'abc' }).opts, {}, '수가 아닌 글은 보내지 않는다');

// 새 파일 경로
eq(cleanEquionPath('분기 모형'), '분기 모형.equion', '확장자를 붙인다');
eq(cleanEquionPath(' sub\\나라.equion '), 'sub/나라.equion', '역슬래시');
eq(cleanEquionPath('./a.EQUION'), 'a.EQUION', '앞의 ./');
eq(cleanEquionPath('../a'), '', '폴더 밖');
eq(cleanEquionPath('a/../../b'), '', '중간의 ..');
eq(cleanEquionPath('C:/x'), '', '드라이브');
eq(cleanEquionPath('.hidden/x'), '', '숨김 폴더');
eq(cleanEquionPath('.equion'), '', '이름 없음');
eq(cleanEquionPath(''), '', '빈 글');
eq(cleanEquionPath('//서버/x'), '서버/x.equion', '앞의 빗금은 뗀다(서버로 가지 않는다)');

// 문서에 넣을 꼴
eq(demoteHeadings('# eq_cp — 나라.equion\n\n요약\n\n## 계수\n\n```text\n# 주석\n```'), '## eq_cp — 나라.equion\n\n요약\n\n### 계수\n\n```text\n# 주석\n```', '제목을 한 단계씩 · 코드 안은 그대로');
eq(demoteHeadings('###### 끝', 2), '###### 끝', '6단계를 넘지 않는다');
eq(demoteHeadings('# 가', 1), '# 가', '단계 1 이면 그대로');

// 판 2 (D252) — 화면 자료를 그리는 계산
const secs = groupSections([{ name: 'source', section: '1. 시작' }, { name: 'name', section: '3. 확인' }, { name: 'title', section: '3. 확인', more: true }, { name: 'example', section: '2. 고르기' }, { name: 'folder', section: '3. 확인' }]);
eq(secs.map((s) => [s.title, s.fields.map((f) => f.name), s.more.map((f) => f.name)]), [['1. 시작', ['source'], []], ['3. 확인', ['name', 'folder'], ['title']], ['2. 고르기', ['example'], []]], '절은 처음 나온 차례 · 접은 칸은 more');
eq(groupSections([{ name: 'a' }, { name: 'b', more: true }]).map((s) => [s.title, s.fields.length, s.more.length]), [['', 1, 1]], '절이 없으면 한 절');
eq(groupSections(null), [], '칸이 없으면 빈 목록');
eq(parseDo('{"open":"나라.equion"}'), { open: '나라.equion' }, '명령 JSON');
eq([parseDo('[1]'), parseDo('글'), parseDo(''), parseDo(null)], [null, null, null, null], '객체가 아니면 null');
eq(fillPrompt('Equion 파일 @{path} 의 {name} — {path}', { path: '분석/나라.equion', name: 'eq_cp' }), 'Equion 파일 @분석/나라.equion 의 eq_cp — 분석/나라.equion', '경로·이름을 채운다');
eq(fillPrompt('{x} @{path}', { path: 'a' }), '{x} @a', '모르는 자리는 그대로');
eq(foldersOf(['자료/원자료/a.csv', '분석/b.equion', 'c.md', '자료\\d.csv']), ['분석', '자료', '자료/원자료'], '위 폴더까지 · 역슬래시');
eq([acceptsFile('자료/A.XLSX', ['.csv', '.xlsx']), acceptsFile('a.md', ['.csv']), acceptsFile('a.md', []), acceptsFile('a.md')], [true, false, true, true], '받는 확장자');
eq(Object.keys(V2_UI), ['blocks', 'fields', 'commands', 'features', 'icons'], '낱말의 묶음');
eq(V2_UI.fields.includes('project-file') && V2_UI.blocks.includes('form') && V2_UI.commands.includes('ask'), true, '쓰는 낱말이 들어 있다');

// 객체 중심 (D255)
eq(fillPrompt('@{path} 의 {names} · {name}', { path: 'a.equion', names: 'Y CP' }), '@a.equion 의 Y CP · ', '여러 이름의 요청 글');
eq(splitNames(joinNames(['Y', 'nara:s1', '내 메모'])), ['Y', 'nara:s1', '내 메모'], '이름들을 자리에 넣고 읽기');
eq(splitNames(''), [], '빈 자리 — 파일 전체');
const osecs = [{ kind: 'series', items: [{ name: 'Y', info: '실질 생산' }, { name: 'CP', info: '민간소비' }] }, { kind: 'scenario', items: [{ name: 'nara:s1', label: 'nara · s1' }] }];
eq(filterSections(osecs, '소비').map((s) => s.items.map((x) => x.name)), [['CP']], '설명으로 거르기 — 빈 묶음은 뺀다');
eq(filterSections(osecs, '· s1').map((s) => s.kind), ['scenario'], '보일 글로 거르기');
eq(filterSections(osecs, ''), osecs, '말이 없으면 그대로');
eq(filterSections(null, 'x'), [], '묶음 없음');
eq(rangeNames(['Y', 'CP', 'I', 'G'], 'I', 'Y'), ['I', 'CP', 'Y'], '거꾸로 고른 범위 — 앞서 누른 것이 첫째');
eq(rangeNames(['Y', 'CP'], 'X', 'CP'), ['CP'], '앞서 누른 것이 보이지 않으면 하나');
eq(rangeNames(['Y', 'CP'], null, 'Y'), ['Y'], '앞서 누른 것이 없음');
eq(aliveNames(['Y', '없음'], osecs), ['Y'], '없어진 이름은 뺀다');
eq(aliveNames(['Y'], undefined), ['Y'], '목록을 모르면 그대로');
const vs = (a, b) => [...Array.from({ length: a }, (_, i) => ({ id: `v${i}`, group: '보기' })), ...Array.from({ length: b }, (_, i) => ({ id: `d${i}`, group: '할 일' }))];
const sizes = (r) => [r.main.map((g) => g.length), r.more.map((g) => g.length)];
eq(sizes(splitVerbs(vs(1, 2), 9)), [[1, 2], []], '짧으면 모두');
eq(sizes(splitVerbs(vs(7, 7), 9)), [[4, 4], [3, 3]], '길면 갈래마다 넷');
eq(sizes(splitVerbs(vs(7, 3), 9)), [[5, 3], [2]], '짧은 갈래의 남은 자리는 다른 갈래가');
eq(sizes(splitVerbs([], 9)), [[], []], '할 일 없음');
eq(splitVerbs([{ id: 'a', group: '할 일' }, { id: 'b', group: '보기' }, { id: 'c', group: '할 일' }], 9).main.map((g) => g.map((x) => x.id)), [['a', 'c'], ['b']], '섞여 와도 갈래로 모은다');
eq(replaceRange('ls CP c dlog(C', 13, 14, 'CP'), { value: 'ls CP c dlog(CP', cursor: 15 }, '치던 낱말만 바꾼다');
eq(replaceRange('an gr Y', 3, 5, 'granger'), { value: 'an granger Y', cursor: 10 }, '가운데 낱말');
eq(replaceRange('ab', 9, 1, 'x'), { value: 'abx', cursor: 3 }, '범위가 이상하면 끝에');
eq(restGhost('an granger', 'an gra'), 'nger', '이어 치면 남은 흐린 글자');
eq(restGhost('an granger', 'an x'), '', '달라지면 지운다');
eq(restGhost('an', 'an'), '', '다 쳤으면 없음');
eq(wantsList({ text: 'an gr', token: { text: 'gr' }, items: [{ insert: 'granger', kind: 'analysis' }] }), true, '치던 낱말');
eq(wantsList({ text: 'ls CP c Y', token: { text: 'Y' }, items: [{ insert: 'Y', kind: 'series' }] }), false, '친 그대로인 하나');
eq(wantsList({ text: 'ls CP c Y ', token: { text: '' }, items: [{ insert: 'Y', kind: 'series' }, { insert: 'CP', kind: 'series' }] }), false, '식 안의 빈자리 — 모두 맞는다');
eq(wantsList({ text: 'ls CP c Y --method ', token: null, items: [{ insert: 'ls', kind: 'choice' }] }), true, '고를 값');
eq(wantsList({ text: '', items: [{ insert: 'ls CP c Y', kind: 'history' }] }), false, '빈 줄의 기록은 저절로 펼치지 않는다');
eq(['ls CP c Y', 'an granger Y', 'an ', 'YD = Y - T', '', '? est', '  show Y'].map(helpTopic), ['ls', 'granger', 'an', 'genr', '', 'est', 'show'], '설명서를 물을 이름');

return { n, fails };
