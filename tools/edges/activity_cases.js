// activitydata.js 의 계산 점검 — 한 일 (D218). rules_check.mjs 가 돌린다 (m: activitydata.js, 끝에서 {n, fails} 를 돌려준다).
const { rangeOf, group, filterDays, matcher, firstLine, promptTitle, dayKey, isDoc } = m;
let n = 0;
const fails = [];
const eq = (got, want, name) => {
  n += 1;
  if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(`${name}: ${JSON.stringify(got)} ≠ ${JSON.stringify(want)}`);
};
const at = (d, h = 10, mi = 0) => { const [y, mo, day] = d.split('-').map(Number); return new Date(y, mo - 1, day, h, mi).getTime(); };

// 기간 — 2026-11-28 은 토요일
const now = new Date(2026, 10, 28, 15, 0);
eq(rangeOf('today', '', now), ['2026-11-28', '2026-11-28'], '오늘');
eq(rangeOf('yesterday', '', now), ['2026-11-27', '2026-11-27'], '어제');
eq(rangeOf('week', '', now), ['2026-11-23', '2026-11-28'], '이번 주는 월요일부터');
eq(rangeOf('lastweek', '', now), ['2026-11-16', '2026-11-22'], '지난 주는 월~일');
eq(rangeOf('month', '', now), ['2026-11-01', '2026-11-28'], '이번 달');
eq(rangeOf('day', '2026-10-05', now), ['2026-10-05', '2026-10-05'], '고른 날');
eq(rangeOf('week', '', new Date(2026, 10, 23, 9)), ['2026-11-23', '2026-11-23'], '월요일이면 그날 하루');
eq(rangeOf('week', '', new Date(2026, 10, 29, 9)), ['2026-11-23', '2026-11-29'], '일요일은 그 주의 끝');
eq(rangeOf('lastweek', '', new Date(2027, 0, 2, 9)), ['2026-12-21', '2026-12-27'], '해를 넘는 지난 주');
eq(rangeOf('month', '', new Date(2026, 1, 28)), ['2026-02-01', '2026-02-28'], '2월');
eq(rangeOf('nonsense', '', now), ['2026-11-23', '2026-11-28'], '모르는 이름은 이번 주');

// 첫 줄·거르기
eq(firstLine('\n  보고서 초안 써 줘\n둘째 줄'), '보고서 초안 써 줘', '첫 줄');
eq(firstLine('가'.repeat(100)).length, 80, '80자까지');
eq(firstLine(''), '', '빈 글');
eq(matcher(''), null, '빈 거르기');
// 세션 제목 — Lectern 요청 글의 같은 앞부분은 뗀다 (실제 Claude 시나리오)
eq(promptTitle("Lectern 작성 안내(D:\\Works\\lectern\\web\\help\\writing.md)의 '리서치 지도' 절을 읽고, @research/a.md 의 질문에 답해 줘. 연결된 것을 모두 읽어"), '@research/a.md 의 질문에 답해 줘. 연결된 것을 모두 읽어', '리서치 요청 글');
eq(promptTitle('Lectern 작성 안내(C:\\x\\writing.md)를 따라 @a.md 의 질문과 답을 엮어 보고서를 새 문서로 써 줘'), '@a.md 의 질문과 답을 엮어 보고서를 새 문서로 써 줘', '보고서 요청 글');
eq(promptTitle("Lectern 작성 안내(C:\\x\\writing.md) 4장의 '색 없이 나누는 법'을 읽고, @a.md 의 그림·차트에 원문이 정한 색을 빼 줘"), '@a.md 의 그림·차트에 원문이 정한 색을 빼 줘', '색 빼기 요청 글');
eq(promptTitle("Read the 'Research map' section of Lectern's writing guide (C:\\x\\writing.en.md) and answer the question of @a.md."), 'answer the question of @a.md.', '영어 요청 글');
eq(promptTitle('보고서 초안 써 줘\n둘째 줄'), '보고서 초안 써 줘', '보통 요청은 그대로');
eq(promptTitle('@src (C:\\Users\\me\\a.md) 를 봐 줘'), '@src 를 봐 줘', '괄호 속 긴 경로는 뗀다');
eq(matcher('보고서 초안')('2026 보고서', '초안 작성'), true, '낱말이 여러 칸에 나뉘어도');
eq(matcher('보고서 최종')('2026 보고서', '초안'), false, '낱말이 하나라도 없으면');
eq(matcher('REPORT')('my report.md'), true, '대소문자 없이');
eq([isDoc('a.md'), isDoc('a.HTML'), isDoc('b.pdf'), isDoc('c.csv'), isDoc('d.png')], [true, true, true, false, false], '문서 형식');

// 날마다 묶기
const P = (over = {}) => ({ root: 'D:\\과제', name: '과제', tab: 't1', files: [], sessions: [], ...over });
const S1 = { id: 's1', title: '보고서 초안', where: '', older: false,
  prompts: [{ at: at('2026-11-27', 14, 2), text: '초안 써 줘' }, { at: at('2026-11-27', 15), text: '그림 더해 줘' }, { at: at('2026-11-28', 9), text: '이어서' }],
  writes: [{ at: at('2026-11-27', 14, 30), path: '보고서.md', op: 'create', gone: false }, { at: at('2026-11-27', 16, 40), path: '보고서.md', op: 'edit', gone: false },
    { at: at('2026-11-27', 16), path: '그림/a.png', op: 'create', gone: false }, { at: at('2026-11-28', 9, 10), path: '보고서.md', op: 'edit', gone: false }] };
const files = [
  { path: '보고서.md', made: at('2026-11-27', 14, 30), changed: at('2026-11-28', 9, 10), copied: false },
  { path: '메모.md', made: null, changed: at('2026-11-27', 11), copied: false },
  { path: '받은.pdf', made: at('2026-11-26', 8), changed: null, copied: true },
  { path: '새.md', made: at('2026-11-26', 9), changed: at('2026-11-26', 18), copied: false },
];
const days = group({ projects: [P({ sessions: [S1], files })] });
eq(days.map((d) => d.key), ['2026-11-28', '2026-11-27', '2026-11-26'], '새 날이 앞');
const d27 = days[1].projects[0];
eq(d27.sessions.length, 1, '27일의 세션 하나');
eq(d27.sessions[0].prompts.map((p) => p.text), ['초안 써 줘', '그림 더해 줘'], '그날의 요청만');
eq(d27.sessions[0].writes.map((w) => [w.path, w.op]), [['보고서.md', 'create'], ['그림/a.png', 'create']], '파일마다 하나, 만든 날은 만듦 — 시각 차례');
eq(d27.sessions[0].writes[0].at, at('2026-11-27', 16, 40), '그날의 마지막 쓰기 시각');
eq([d27.sessions[0].start, d27.sessions[0].end], [at('2026-11-27', 14, 2), at('2026-11-27', 16, 40)], '그날의 처음과 끝');
eq(d27.files.map((f) => [f.path, f.kind]), [['메모.md', 'changed']], '세션이 쓴 파일은 그 밖에 바뀐 파일에서 뺀다');
const d28 = days[0].projects[0];
eq(d28.sessions[0].writes.map((w) => [w.path, w.op]), [['보고서.md', 'edit']], '다음 날은 고침');
eq(d28.files, [], '28일에 고친 보고서는 세션 아래에만');
const d26 = days[2].projects[0];
eq(d26.files.map((f) => [f.path, f.kind]), [['받은.pdf', 'copied'], ['새.md', 'made']], '복사해 온 것은 가져옴, 같은 날 고친 것은 만듦 하나');
eq(group({ projects: [P({ files: [{ path: 'x.md', made: null, changed: at('2026-11-20'), copied: true }] })] }), [], '가져온 파일의 고친 시각(원본의 것)은 싣지 않는다');
eq(group({ projects: [P({ error: 'missing' }), P({ root: 'E:\\b', name: 'b', error: 'slow' })] }), [], '읽지 못한 프로젝트는 건너뛴다');
eq(group(null), [], '재료가 없으면');

// 두 프로젝트 — 같은 날 따로
const two = group({ projects: [P({ files: [{ path: 'a.md', made: at('2026-11-27'), changed: null, copied: false }] }),
  P({ root: 'E:\\둘', name: '둘', tab: null, files: [{ path: 'b.md', made: null, changed: at('2026-11-27', 12), copied: false }] })] });
eq(two[0].projects.map((x) => x.p.name), ['과제', '둘'], '프로젝트마다 따로, 서버의 차례');
const otherRoot = group({ projects: [P({ sessions: [{ ...S1, writes: [S1.writes[0]] }], files: [] }), P({ root: 'E:\\둘', name: '둘', files: [{ path: '보고서.md', made: at('2026-11-27', 14, 30), changed: null, copied: false }] })] });
eq(otherRoot[1].projects.find((x) => x.p.name === '둘').files.length, 1, '다른 프로젝트의 같은 이름은 빼지 않는다');

// 세션의 쓰기만 있는 날 (요청 없이 — 자정을 넘긴 작업)
const late = group({ projects: [P({ sessions: [{ id: 's2', title: null, prompts: [{ at: at('2026-11-27', 23, 50), text: '밤 작업' }], writes: [{ at: at('2026-11-28', 0, 20), path: 'z.md', op: 'create', gone: true }] }] })] });
eq(late[0].projects[0].sessions[0].prompts, [], '다음 날에는 요청 없이 쓰기만');
eq(late[0].projects[0].sessions[0].writes[0].gone, true, '지금 없는 파일');

// 거르기
const title = (p, path, given) => (path === '메모.md' ? '11월 회의' : given || '');
eq(filterDays(days, '').length, 3, '빈 거르기는 그대로');
eq(filterDays(days, '회의', title).map((d) => d.key), ['2026-11-27'], '파일 제목으로');
eq(filterDays(days, '회의', title)[0].projects[0].sessions, [], '맞지 않은 세션은 뺀다');
eq(filterDays(days, '그림 더해').map((d) => d.key), ['2026-11-27'], '요청 글로 — 그날의 요청에 있어야');
eq(filterDays(days, '보고서 초안').map((d) => d.key), ['2026-11-28', '2026-11-27'], '세션 제목은 날마다');
eq(filterDays(days, '받은').map((d) => [d.key, d.projects[0].files.map((f) => f.path)]), [['2026-11-26', ['받은.pdf']]], '파일 이름으로');
eq(filterDays(days, '없는낱말'), [], '맞는 것이 없으면 빈 목록');
eq(dayKey(at('2026-11-27', 23, 59)), '2026-11-27', '날은 이 컴퓨터의 시각으로');

return { n, fails };
