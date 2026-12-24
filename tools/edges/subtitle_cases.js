// 문서의 부제 (subtitle.js, D266) — 표 점검과 임의의 글. m: 모듈. tools/rules_check.mjs 가 돌린다
const { subtitleOf, setSubtitle, titleLine } = m;
let n = 0;
const fails = [];
const eq = (got, want, what) => { n += 1; if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(`${what}: ${JSON.stringify(got)} ≠ ${JSON.stringify(want)}`); };
const L = (s) => s.split('\n');
const read = (value, key = '부제') => subtitleOf(['---', `${key}: ${value}`, '---', '# 제목'])?.text;

// 읽기
eq(subtitleOf(L('---\n제목: 가\n부제: 비축을 늘린다\n---\n# 가')), { a: 3, b: 3, key: '부제', text: '비축을 늘린다' }, '한국어 키');
eq(subtitleOf(L('---\nsubtitle: Buy in thirds\n---\n# T'))?.text, 'Buy in thirds', '영어 키');
eq(subtitleOf(L('---\n부제목: 나\n---\n# T'))?.key, '부제목', '부제목');
eq(subtitleOf(L('---\n부제: 나\nsubtitle: B\n---\n# T'))?.text, 'B', '둘 다면 영어 키 — Word·지면 틀과 같게');
eq(subtitleOf(L('# 제목\n\n부제: 본문의 글')), null, '설정 밖의 줄은 아니다');
eq(subtitleOf(L('---\nmarp: true\n부제: 가\n---\n# 제목')), null, '슬라이드는 아니다');
eq(subtitleOf(L('---\n저자:\n  부제: 안쪽\n---\n# 제목')), null, '들여 쓴 키는 아니다');
eq(subtitleOf(L('---\n부제: 가')), null, '닫히지 않은 설정');
eq(subtitleOf(['']), null, '빈 문서');
eq(read(''), '', '빈 값');
eq(read('"비축: 40일분"'), '비축: 40일분', '큰따옴표');
eq(read("'그''s 말'"), "그's 말", '작은따옴표 안의 두 개');
eq(read('"\\"비축\\" 전략"'), '"비축" 전략', '큰따옴표 안의 \\"');
eq(read('[가, 나]'), '가, 나', '목록 꼴');
eq(read('글이다 # 주석'), '글이다', '끝의 주석');
eq(read('C#과 F#'), 'C#과 F#', '# 은 빈칸 뒤에서만 주석');
eq(subtitleOf(L('---\n부제: |\n  첫 줄\n  둘째 줄\n기관: 다\n---\n# 가')), { a: 2, b: 4, key: '부제', text: '첫 줄 둘째 줄' }, '블록 글');
eq(subtitleOf(L('---\n부제: 앞 글\n  이어 쓴 글\n---\n# 가')), { a: 2, b: 3, key: '부제', text: '앞 글 이어 쓴 글' }, '이어 쓴 줄');

// 제목의 줄
eq(titleLine(L('---\n부제: 가\n---\n\n# 제목\n\n글')), 5, '설정 뒤의 제목');
eq(titleLine(L('앞 글\n\n# 제목')), 3, '제목 앞에 글이 있어도 첫 제목이면');
eq(titleLine(L('# 1장\n\n# 2장')), 1, '제목이 여럿이면 첫째');
eq(titleLine(L('## 절\n\n# 제목')), 0, '첫 제목이 ## 이면 없다');
eq(titleLine(L('제목\n===\n\n글')), 1, '밑줄로 쓴 제목');
eq(titleLine(L('절\n---\n\n# 제목')), 0, '밑줄로 쓴 절이 먼저');
eq(titleLine(L('```\n# 코드\n```\n\n글')), 0, '코드 속의 # 은 아니다');

// 넣기
eq(setSubtitle(L('# 제목\n\n글'), '나눠 산다'), { lines: L('---\n부제: 나눠 산다\n---\n\n# 제목\n\n글'), line: 2 }, '설정이 없으면 만든다');
eq(setSubtitle(L('# 제목'), 'Buy', { en: true }).lines[1], 'subtitle: Buy', '영어 화면이면 subtitle');
eq(setSubtitle(L('---\ntitle: T\nauthor: A\n---\n# T'), '가').lines, L('---\ntitle: T\nsubtitle: 가\nauthor: A\n---\n# T'), '영어 키의 문서면 영어로, title 아래에');
eq(setSubtitle(L('---\n기관: 다\n제목: 가\n---\n# 가'), '나').lines, L('---\n기관: 다\n제목: 가\n부제: 나\n---\n# 가'), '제목 키 아래에');
eq(setSubtitle(L('---\n기관: 다\n---\n# 가'), '나'), { lines: L('---\n부제: 나\n기관: 다\n---\n# 가'), line: 2 }, '제목 키가 없으면 맨 앞에');
eq(setSubtitle(L('---\n---\n# 가'), '나').lines, L('---\n부제: 나\n---\n# 가'), '빈 설정');
eq(setSubtitle(L('---\n보통 글이다\n---\n# 가'), '나'), { error: 'front' }, '가로줄 사이의 글은 설정이 아니다 — 고치지 않는다');
eq(setSubtitle(L('---\nmarp: true\n---\n# 가'), '나'), { error: 'front' }, '슬라이드에는 넣지 않는다');
eq(setSubtitle(L('# 가'), '  '), { lines: L('# 가'), line: 0 }, '빈 글은 넣지 않는다');
eq(setSubtitle(['', '# 가'], '나').lines, ['---', '부제: 나', '---', '', '# 가'], '맨 앞이 빈 줄이면 빈 줄을 더하지 않는다');

// 고치기·지우기
eq(setSubtitle(L('---\n부제: 가\n기관: 다\n---\n# 가'), '나'), { lines: L('---\n부제: 나\n기관: 다\n---\n# 가'), line: 2 }, '그 줄만');
eq(setSubtitle(L('---\n부제: |\n  첫 줄\n  둘째\n기관: 다\n---\n# 가'), '나').lines, L('---\n부제: 나\n기관: 다\n---\n# 가'), '여러 줄이던 값은 한 줄로');
eq(setSubtitle(L('---\n부제: 가\n기관: 다\n---\n# 가'), ''), { lines: L('---\n기관: 다\n---\n# 가'), line: 0 }, '지우면 그 줄만');
eq(setSubtitle(L('---\n부제: 가\n---\n\n# 가\n\n글'), '').lines, L('# 가\n\n글'), '부제만 있던 설정은 함께 걷는다');
eq(setSubtitle(L('---\n부제:\n---\n# 가'), '나').lines, L('---\n부제: 나\n---\n# 가'), '비어 있던 키를 채운다');
eq(setSubtitle(L('---\n부제: 가\n부제: 옛것\n---\n# 가'), '나').lines, L('---\n부제: 나\n부제: 옛것\n---\n# 가'), '키가 둘이면 앞의 것');

// 쓴 값은 그대로 읽힌다
const said = (text) => { const r = setSubtitle(L('# 제목\n\n글'), text); return r.lines[1].replace(/^부제: /, ''); };
eq(said('비축을 늘리고 분기 구매를 나눈다'), '비축을 늘리고 분기 구매를 나눈다', '보통 글은 따옴표 없이');
eq(said('결론: 나눠 산다'), '"결론: 나눠 산다"', '쌍점 뒤 빈칸');
eq(said('9:30 회의'), '9:30 회의', '빈칸 없는 쌍점은 그대로');
eq(said('# 하나'), '"# 하나"', '# 으로 시작');
eq(said('"비축"의 뜻: 둘'), '\'"비축"의 뜻: 둘\'', '큰따옴표가 들면 작은따옴표로');
eq(said('- 비축 -'), '"- 비축 -"', '줄표');
eq(said('–비축–'), '–비축–', '긴 줄표는 그대로');
eq(said('on'), '"on"', '참·거짓으로 읽힐 낱말');

let seed = 20261224;
const rand = (k) => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed % k; };
const BITS = ['비축', '구매', ' ', ' ', ': ', ':', '#', ' #', '"', "'", "''", '\\', '- ', '[', ']', '{', '|', '>', '*', '&', '%', '@', '`', ',', '40%', 'yes', '—', '?', '!', '~', 'a', '.'];
const problems = [];
const DOCS = ['# 제목\n\n글', '---\ntitle: T\n---\n\n# T\n\n글', '---\n제목: 가\n기관: 나\n---\n# 가', '---\ntags:\n  - a\n  - b\n---\n\n# 가\n\n---\n\n글', '\n# 가', '---\n날짜: 2026-07-04\n# 주석\n\n기관: 나\n---\n\n글'];
const runs = 4000;
for (let i = 0; i < runs && problems.length < 8; i += 1) {
  const doc = L(DOCS[rand(DOCS.length)]);
  const text = Array.from({ length: 1 + rand(7) }, () => BITS[rand(BITS.length)]).join('').replace(/\s+/g, ' ').trim();
  if (!text) continue;
  const made = setSubtitle(doc, text);
  const got = made.lines && subtitleOf(made.lines);
  if (got?.text !== text || got.a !== made.line) { problems.push(`${JSON.stringify(text)} → ${made.lines?.[made.line - 1]} → ${JSON.stringify(got?.text)}`); continue; }
  const rest = (x) => x.filter((s) => s.trim()).join('\n');
  const back = setSubtitle(made.lines, '');
  if (rest(back.lines) !== rest(doc)) problems.push(`지웠더니 다른 줄이 바뀌었다: ${JSON.stringify(doc)} → ${JSON.stringify(back.lines)}`);
  if (doc[0] !== '' && JSON.stringify(back.lines) !== JSON.stringify(doc)) problems.push(`넣고 지우면 그대로여야 한다: ${JSON.stringify(doc)} → ${JSON.stringify(back.lines)}`);
}
return { n, fails, problems, runs };
