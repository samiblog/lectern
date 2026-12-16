// askdata.js 의 계산 점검 (D235 — rules_check.mjs 가 돌린다, m: askdata.js). 끝에서 {n, fails} 를 돌려준다.
// 서버 lectern/marks.py 와 같은 규칙인지 — 같은 글을 tests/test_marks.py 가 본다.
const { asksIn, bareOf, shortOf, sameAsk, solvedLine, ASK_TEXT } = m;
let n = 0;
const fails = [];
const eq = (got, want, name) => {
  n += 1;
  const show = (x) => JSON.stringify(x);
  if (show(got) !== show(want)) fails.push(`${name}: ${show(got)} ≠ ${show(want)}`);
};

eq(bareOf('**헤지**   <b>비율</b>  `x`'), '헤지 비율 x', '태그·서식 표시를 걷고 빈칸을 하나로');
eq(shortOf('가'.repeat(ASK_TEXT + 5)).length, ASK_TEXT, '길면 줄인다');
eq(shortOf('가'.repeat(ASK_TEXT + 5)).endsWith('…'), true, '줄이면 … 로 끝난다');

const doc = ['# 구리', '', '가 <mark class="ask">헤지 **비율**</mark> 와 <mark>노랑</mark> 와 <mark class="ask">콘탱고</mark>',
  '`<mark class="ask">문장 속 코드</mark>`', '```', '<mark class="ask">블록 안</mark>', '```', '> <mark class="ask">인용 안</mark>', '~~~~', '```', '<mark class="ask">네 물결 안</mark>', '~~~~'];
eq(asksIn(doc).map((a) => [a.line, a.text]), [[3, '헤지 비율'], [3, '콘탱고'], [8, '인용 안']], '물음만, 코드 밖만, 줄 번호는 1부터');
const long = asksIn([`<mark class="ask">${'가'.repeat(100)}</mark>`])[0];
eq([long.key.length, long.text.length], [100, ASK_TEXT], 'key 는 줄이지 않은 글');

eq(sameAsk('헤지 비율', '헤지 비율'), true, '같은 글');
eq(sameAsk('헤지  **비율**', '헤지 비율'), true, '서식·빈칸은 보지 않는다');
eq(sameAsk('먼 달 가격이 가까운 달보다 높다', '먼 달 가격이…'), true, '풀이 쪽이 줄였으면 앞부분');
eq(sameAsk('먼 달', '먼 달 가격이…'), false, '앞부분이 다르면 아니다');
eq(sameAsk('가', '…'), false, '… 하나는 아무것과도 맞지 않는다');

const items = [{ path: 'research/구리.md', key: '헤지 비율', line: 3 }, { path: 'b.md', key: '콘탱고', line: 9 }];
eq(solvedLine('research/구리.md', '헤지 비율', items), 3, '풀이의 줄');
eq(solvedLine('research/구리.md', '콘탱고', items), 0, '다른 문서의 풀이는 아니다');
eq(solvedLine('a.md', '가', null), 0, '풀이 문서가 없으면 0');

return { n, fails };
