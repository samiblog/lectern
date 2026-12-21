// equiondata.js 의 계산 점검 — Equion 화면 (D249). rules_check.mjs 가 돌린다 (m: equiondata.js, 끝에서 {n, fails} 를 돌려준다).
const { splitWords, splitLines, fieldShape, nameLists, buildRequest, cleanEquionPath, demoteHeadings, V2_UI, groupSections, parseDo, fillPrompt, foldersOf, acceptsFile } = m;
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

return { n, fails };
