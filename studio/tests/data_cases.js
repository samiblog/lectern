// data.js 의 계산 점검 — 분석 공간 (S2). tools/rules_check.mjs 가 돌린다 (m: studio/web/js/data.js, 끝에서 {n, fails} 를 돌려준다).
const { demoteHeadings, V2_UI, groupSections, isRowSection, layoutSections, parseDo, fillPrompt, foldersOf, acceptsFile, joinNames, filterSections, rangeNames, aliveNames, splitVerbs,
  replaceRange, restGhost, wantsList, helpTopic, madeName, worthWindow, mergeLog, scriptOf, undoKey, progressView, orderSections, byName, nameGrid, TILES, seat, fillSeats, shellPath, renamedOf, renameIn } = m;
let n = 0;
const fails = [];
const eq = (got, want, name) => {
  n += 1;
  if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(`${name}: ${JSON.stringify(got)} ≠ ${JSON.stringify(want)}`);
};

// 문서에 넣을 꼴
eq(demoteHeadings('# eq_cp — 나라.equion\n\n요약\n\n## 계수\n\n```text\n# 주석\n```'), '## eq_cp — 나라.equion\n\n요약\n\n### 계수\n\n```text\n# 주석\n```', '제목을 한 단계씩 · 코드 안은 그대로');
eq(demoteHeadings('###### 끝', 2), '###### 끝', '6단계를 넘지 않는다');
eq(demoteHeadings('# 가', 1), '# 가', '단계 1 이면 그대로');

// 화면 자료를 그리는 계산
const secs = groupSections([{ name: 'source', section: '1. 시작' }, { name: 'name', section: '3. 확인' }, { name: 'title', section: '3. 확인', more: true }, { name: 'example', section: '2. 고르기' }, { name: 'folder', section: '3. 확인' }]);
eq(secs.map((s) => [s.title, s.fields.map((f) => f.name), s.more.map((f) => f.name)]), [['1. 시작', ['source'], []], ['3. 확인', ['name', 'folder'], ['title']], ['2. 고르기', ['example'], []]], '절은 처음 나온 차례 · 접은 칸은 more');
eq(groupSections([{ name: 'a' }, { name: 'b', more: true }]).map((s) => [s.title, s.fields.length, s.more.length]), [['', 1, 1]], '절이 없으면 한 절');
eq(groupSections(null), [], '칸이 없으면 빈 목록');
const cell = (section, label, row = true) => ({ name: `${section}:${label}`, label, section, ...(row ? { row: true } : {}) });
const three = (section) => ['축', '모양', '값'].map((x) => cell(section, x));
const laid = layoutSections(groupSections([{ name: 'a:name', label: '이름' }, ...three('Y'), ...three('CP'), cell('왼쪽 축', '제목'), cell('왼쪽 축', '범위'), { name: 'o:legend', label: '범례', section: '범례' }, ...three('R')]));
eq(laid.map((x) => (x.rows ? x.rows.map((r) => [r.section.title, r.head]) : x.section.title)), ['', [['Y', true], ['CP', false], ['왼쪽 축', true]], '범례', [['R', true]]], '한 줄 절은 묶고, 칸 이름이 달라질 때만 다시 보인다');
eq([isRowSection({ title: 'Y', fields: three('Y'), more: [] }), isRowSection({ title: 'Y', fields: [...three('Y'), cell('Y', '색', false)], more: [] }), isRowSection({ title: 'Y', fields: three('Y'), more: [cell('Y', '색')] }), isRowSection({ title: '', fields: [], more: [] })],
  [true, false, false, false], '모든 칸이 row 이고 접은 칸이 없을 때만 한 줄');
eq(layoutSections([]), [], '절이 없으면 빈 목록');
eq(parseDo('{"open":"나라.equion"}'), { open: '나라.equion' }, '명령 JSON');
eq([parseDo('[1]'), parseDo('글'), parseDo(''), parseDo(null)], [null, null, null, null], '객체가 아니면 null');
eq(fillPrompt('Equion 파일 @{path} 의 {name} — {path}', { path: '분석/나라.equion', name: 'eq_cp' }), 'Equion 파일 @분석/나라.equion 의 eq_cp — 분석/나라.equion', '경로·이름을 채운다');
eq(fillPrompt('{x} @{path}', { path: 'a' }), '{x} @a', '모르는 자리는 그대로');
eq(foldersOf(['자료/원자료/a.csv', '분석/b.equion', 'c.md', '자료\\d.csv']), ['분석', '자료', '자료/원자료'], '위 폴더까지 · 역슬래시');
eq([acceptsFile('자료/A.XLSX', ['.csv', '.xlsx']), acceptsFile('a.md', ['.csv']), acceptsFile('a.md', []), acceptsFile('a.md')], [true, false, true, true], '받는 확장자');
eq(Object.keys(V2_UI), ['blocks', 'fields', 'commands', 'features', 'icons'], '낱말의 묶음');
eq(V2_UI.fields.includes('project-file') && V2_UI.blocks.includes('form') && V2_UI.commands.includes('ask'), true, '쓰는 낱말이 들어 있다');

// 객체 목록 · 할 일 메뉴 · 명령 줄
eq(fillPrompt('@{path} 의 {names} · {name}', { path: 'a.equion', names: 'Y CP' }), '@a.equion 의 Y CP · ', '여러 이름의 요청 글');
eq([joinNames(['Y', 'nara:s1']), joinNames([]), joinNames(null)], ['Y\nnara:s1', '', ''], '창 하나를 가리키는 이름들 — 빈 것은 파일 개요');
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

// 변수의 이름판 (S11)
eq(orderSections([{ kind: 'series' }, { kind: 'result' }, { kind: 'group' }, { kind: 'equation' }]).map((s) => s.kind), ['group', 'equation', 'series', 'result'], '만든 것이 먼저 — 변수와 풀이 결과는 아래로');
eq([orderSections(null), byName(null)], [[], []], '묶음이 없음');
eq(byName([{ name: 'x10' }, { name: 'X2' }, { name: 'CP' }, { name: 'm:b', label: 'a · b' }]).map((x) => x.name), ['m:b', 'CP', 'X2', 'x10'], '이름 차례 — 대소문자 없이, 숫자는 크기로, 보이는 이름으로');
eq(nameGrid([40, 40, 40, 40, 40], 240), { cols: 6, spans: [1, 1, 1, 1, 1] }, '한 칸에 드는 만큼');
eq(nameGrid([20, 20, 20], 240), { cols: 6, spans: [1, 1, 1] }, '한 글자 이름도 누를 만한 폭은 둔다');
eq(nameGrid([50, 50, 50, 50, 150], 240), { cols: 4, spans: [1, 1, 1, 1, 3] }, '다섯에 하나는 긴 이름 — 열을 줄이지 않고 칸 여럿을');
eq(nameGrid([50, 50, 50, 150, 150], 240), { cols: 1, spans: [1, 1, 1, 1, 1] }, '긴 이름이 많으면 열을 줄인다');
eq([nameGrid([], 240).cols, nameGrid([500], 240), nameGrid([30], 10)], [6, { cols: 1, spans: [1] }, { cols: 1, spans: [1] }], '빈 묶음 · 폭보다 긴 이름 · 아주 좁은 창');
eq(nameGrid([50, 50, 50, 50, 50, 50, 50, 50, 50, 900], 240).spans.at(-1), 4, '칸은 열의 수를 넘지 않는다');

// 창과 출력 기록 (S2)
const file = [{ kind: 'series', items: [{ name: 'dy', kind: 'series' }] }, { kind: 'equation', items: [{ name: 'eq1', kind: 'equation' }] }, { kind: 'result', items: [{ name: 'CP_0', kind: 'series' }] },
  { kind: 'other', items: [{ name: 'g1', kind: 'group' }, { name: 'sol', kind: 'solution' }] }];
eq(madeName({ changed: true, data: { name: 'eq1' } }, file), 'eq1', '만든 추정식은 창으로');
eq(madeName({ changed: true, data: { name: 'g1' } }, file), 'g1', '만든 그룹도');
eq([madeName({ changed: true, data: { name: 'dy' } }, file), madeName({ changed: true, data: { name: 'CP_0' } }, file), madeName({ changed: true, data: { name: 'sol' } }, file)], ['', '', ''], '시리즈·풀이는 기록의 한 줄로');
eq([madeName({ changed: false, data: { name: 'eq1' } }, file), madeName({ changed: true, data: { name: '없음' } }, file), madeName({ changed: true, data: {} }, file), madeName(null, null)], ['', '', '', ''], '보기만 한 것·지운 것·이름 없음');
eq([worthWindow({ changed: false, md: '한 줄' }), worthWindow({ changed: true, md: '저장했습니다' }), worthWindow({ changed: true, md: '# 가\n\n| a | b |\n| - | - |' }), worthWindow({ changed: true, md: '```vega-lite\n{}\n```' })],
  [true, false, true, true], '창으로 볼 만한 결과');
const past = [{ cmd: 'ls CP c Y', at: '2026-12-22T10:00:05', who: 'lectern' }, { cmd: 'x = Y', at: '2026-12-22T10:00:00', who: 'claude' }];   // 새것 먼저
const mine = [{ cmd: 'x = Yy', typed: 'x = Yy', at: '2026-12-22T09:59:00', error: '없는 시리즈' }, { cmd: 'show Y', at: '2026-12-22T10:00:02', md: '# Y' }, { cmd: 'ls CP c Y', typed: 'ls CP c Y', at: '2026-12-22T10:00:06', changed: true, md: '# eq' }];
const log = mergeLog(past, mine);
eq(log.map((x) => x.cmd), ['x = Yy', 'x = Y', 'show Y', 'ls CP c Y'], '시간 차례 — 같은 일은 한 줄');
eq([log[3].md, log[3].who, log[1].md], ['# eq', 'lectern', undefined], '고친 일의 결과는 파일에 남은 줄에 붙는다');
eq(mergeLog(past, [{ cmd: 'x = Y', at: '2026-12-22T11:00:00', changed: true, md: 'z' }]).map((x) => x.md), [undefined, undefined], '파일의 기록에 없는 고친 일은 뺀다 — 시각이 먼 것은 다른 일');
eq(mergeLog(null, [{ cmd: 'x = Y', at: '2026-12-22T11:00:00', changed: true, md: 'z' }]).length, 1, '기록을 아직 읽지 못했으면 여기서 한 것을 둔다');
const taken = [{ cmd: 'ls CP c Y', at: '2026-12-22T10:00:05', who: 'lectern', undone: true }, { cmd: 'x = Y', at: '2026-12-22T10:00:00', who: 'claude' }];
eq(mergeLog(taken, mine).filter((x) => x.changed).map((x) => [x.cmd, !!x.undone, x.md]), [['x = Y', false, undefined], ['ls CP c Y', true, '# eq']], '되돌린 줄은 제자리에 — 그때의 결과도 남는다');
eq(scriptOf(mergeLog(taken, mine)), 'x = Y', '모두 복사에서 되돌린 줄은 뺀다');
eq(progressView({ state: 'running', seconds: 12.7, text: '모형 풀이 — 2024Q2', done: 120, total: 400 }), { waiting: false, head: '모형 풀이 — 2024Q2', count: '120/400', share: 0.3, time: 12 }, '진행 — 얼마나 왔는지');
eq(progressView({ state: 'running', seconds: 1.2, text: '', done: 1500 }), { waiting: false, head: '', count: '1,500', share: null, time: 0 }, '진행 — 끝을 모르면 막대가 없다');
eq([progressView({ state: 'waiting' }).waiting, progressView({ state: 'running', seconds: 4 }).time, progressView(null).share], [true, 4, null], '진행 — 줄 서 있거나 아직 모르거나');
eq([undoKey({ at: 'a', cmd: 'b' }), undoKey(null)], ['a\nb', ''], '한 일을 가리키는 글');
eq(mergeLog([{ cmd: 'a', at: '2026-12-22T10:00:01' }, { cmd: 'a', at: '2026-12-22T10:00:00' }], [{ cmd: 'a', at: '2026-12-22T10:00:00', changed: true, md: '1' }, { cmd: 'a', at: '2026-12-22T10:00:01', changed: true, md: '2' }]).map((x) => x.md), ['1', '2'], '같은 명령 둘은 가까운 것끼리');
eq([mergeLog(null, null), mergeLog([], [{ cmd: 'a', at: '깨짐' }]).length], [[], 1], '빈 기록·이상한 시각');
eq(scriptOf(log), 'x = Y\nls CP c Y', '모두 복사 — 파일을 고친 명령만');
eq(scriptOf(null), '', '기록 없음');

// 창을 나란히 (S12) — 자리마다의 창
eq([seat([], 2, 'a', null), seat(['a'], 2, 'b', 'a'), seat(['a', 'b'], 2, 'c', 'b'), seat(['a', 'b'], 2, 'a', 'b')], [['a', null], ['a', 'b'], ['a', 'c'], ['a', 'b']], '빈 자리 먼저, 없으면 지금 창의 자리, 보이면 그대로');
eq([seat(['a', 'b'], 2, 'c', 'b', true), seat(['a', 'b', 'c', 'd'], 4, 'e', 'd', true), seat(['a', null, 'c'], 4, 'e', 'a', true)], [['c', 'b'], ['e', 'b', 'c', 'd'], ['a', 'e', 'c', null]], '옆에 — 지금 창은 둔다');
eq([fillSeats([], 2, ['a', 'b', 'c'], 'b', 2), fillSeats(['b', null, 'x'], 4, ['a', 'b', 'c'], 'b'), fillSeats(['a', null], 2, ['a'], 'a')], [['b', 'c'], ['b', 'a', 'c', null], ['a', null]], '빈 자리를 안 보이는 창으로 — 없어진 창은 뺀다');
eq([fillSeats(['a', 'b'], 2, ['a', 'b', 'c'], 'c'), fillSeats([], 2, [], null), fillSeats(['a', 'b', 'c', 'd'], 2, ['a', 'b', 'c', 'd'], 'd')], [['c', 'b'], [null, null], ['d', 'b']], '지금 창은 늘 보인다');
eq(Object.values(TILES), [2, 2, 4], '모양마다의 자리');

eq(['소비.equion', '분석/나라-2.equion', '거시 자료.equion', 'a&b.equion', 'a(1).equion', ''].map(shellPath), ['소비.equion', '분석/나라-2.equion', '"거시 자료.equion"', '"a&b.equion"', '"a(1).equion"', ''], '터미널에 붙일 경로');
eq(fillPrompt('@{path} — equion {path} show {name}', { path: '거시 자료.equion', name: 'Y' }), '@거시 자료.equion — equion "거시 자료.equion" show Y', '요청 글의 명령에도');
eq(renamedOf({ data: { renamed: [['CP', 'CONS'], ['a'], 'x', ['CP_0', 'CONS_0'], [1, 2]] } }), [['CP', 'CONS'], ['CP_0', 'CONS_0']], '바뀐 이름');
eq([renamedOf({}), renamedOf(null), renamedOf({ data: { renamed: 'CP' } })], [[], [], []], '바뀐 이름이 없으면 빈 목록');
eq(renameIn(['CP', 'CPI', 'dlog(CP)', 'dlog(CP(-1)) / CPI', 'nara:CP', 'Y'], [['CP', 'CONS'], ['CONS', 'X']]), ['CONS', 'CPI', 'dlog(CONS)', 'dlog(CONS(-1)) / CPI', 'nara:CONS', 'Y'], '이름 전체가 같은 것만, 한 번만');
eq(renameIn(['소비', '소비_0'], [['소비', '민간소비']]), ['민간소비', '소비_0'], '한글 이름');
return { n, fails };
