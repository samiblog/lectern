// doctree.js 의 점검 (D262 — rules_check.mjs 가 돌린다, m: doctree.js). 끝에서 {n, fails, runs, problems} 를 돌려준다.
const { docTree, flatten, nodeAtLine, runsOf, firstSentence, keysOf, visibleText } = m;
let n = 0;
const fails = [];
const eq = (got, want, name) => {
  n += 1;
  const show = (x) => JSON.stringify(x);
  if (show(got) !== show(want)) fails.push(`${name}: ${show(got)} ≠ ${show(want)}`);
};
/** 나무 → '종류:글(하위 …)' 한 줄 */
const show = (x) => `${x.kind}${x.kind === 'item' && x.task ? (x.task === 'x' ? '✓' : '□') : ''}:${visibleText(x.caption ?? x.text ?? '') || x.name || ''}${x.children.length ? `(${x.children.map(show).join(' ')})` : ''}`;
const tree = (src, opts) => show(docTree(src.split('\n'), opts));
const spans = (src) => flatten(docTree(src.split('\n'))).map(({ node }) => `${node.kind[0]}${node.a}-${node.b}`).join(' ');

// 제목
eq(tree('# 가\n\n## 나\n\n글.\n\n### 다\n\n## 라'), 'root:가(head:나(para:글. head:다) head:라)', '제목의 수준');
eq(tree('## 나\n\n## 라', { name: '파일' }), 'root:파일(head:나 head:라)', '# 제목이 없으면 파일 이름');
eq(tree('# 가\n\n글\n\n# 나\n\n글2', { name: '파일' }), 'root:파일(head:가(para:글) head:나(para:글2))', '# 제목이 여럿이면 가지로');
eq(tree('가\n=\n\n나\n-\n\n글', { name: '파일' }), 'root:파일(head:가(head:나(para:글)))', '한 글자 밑줄도 제목 — 문서가 그리는 대로');
eq(tree('머리글\n\n# 가\n\n## 나', { name: '파일' }), 'root:가(para:머리글 head:나)', '제목 앞의 글');
eq(tree('## 나\n\n# 가\n\n글', { name: '파일' }), 'root:파일(head:나 head:가(para:글))', '# 이 맨 앞이 아니면 문서 제목이 아니다');
eq(tree('# 가\n\n#### 깊은\n\n## 나'), 'root:가(head:깊은 head:나)', '수준을 건너뛴 제목');
eq(tree('---\ntitle: x\n---\n\n# 가\n\n글'), 'root:가(para:글)', '머리 설정은 뺀다');
eq(tree('', { name: '빈' }), 'root:빈', '빈 문서');
eq(tree('# 가 **굵게** `코드` #'), 'root:가 굵게 코드', '제목의 서식과 닫는 #');

// 목록
eq(tree('# 가\n\n- 하나\n  - 둘\n    - 셋\n  - 넷\n- 다섯'), 'root:가(item:하나(item:둘(item:셋) item:넷) item:다섯)', '목록의 수준');
eq(tree('# 가\n\n1. 하나\n   이어 쓴 줄\n\n   둘째 문단\n2. 둘'), 'root:가(item:하나 이어 쓴 줄(para:둘째 문단) item:둘)', '항목 안의 이어 쓴 줄과 문단');
eq(tree('# 가\n\n- [ ] 할 일\n- [x] 한 일'), 'root:가(item□:할 일 item✓:한 일)', '할 일');
eq(tree('# 가\n\n- 하나\n\n글\n\n- 둘'), 'root:가(item:하나 para:글 item:둘)', '목록 뒤의 글은 항목 밖');
eq(tree('# 가\n\n- 하나\n\n  | a | b |\n  |---|---|\n  | 1 | 2 |\n- 둘'), 'root:가(item:하나(table:a · b) item:둘)', '항목 안의 표');
eq(docTree(['3) 셋', '4) 넷']).children.map((x) => x.num), ['3)', '4)'], '번호');
// 글머리 글자 목록 (D192)
eq(tree('# 가\n\n□ 하나\nㅇ 둘\n- 셋\nㅇ 넷\n□ 다섯'), 'root:가(item:하나(item:둘(item:셋) item:넷) item:다섯)', '□ > ○ > -');
eq(tree('# 가\n\n□ 하나\n\nㅇ 둘\n\n- 셋\n- 넷\n\n□ 다섯'), 'root:가(item:하나(item:둘(item:셋 item:넷)) item:다섯)', '빈 줄로 띄어 쓴 글머리 글자');
eq(tree('# 가\n\n□ 배경\n\n서술 글.\n\n| a |\n|---|\n| 1 |\n\n1. 번호\n\n□ 결론\n\nㅇ 둘\n\n### 다'), 'root:가(item:배경(para:서술 글. table:a item:번호) item:결론(item:둘) head:다)', '작은 제목처럼 쓴 □ — 다음 □ 까지가 그 아래');
eq(tree('# 가\n\n□ 하나\n□ 둘\n\n맺는 글'), 'root:가(item:하나 item:둘 para:맺는 글)', '□ 를 여럿 이어 쓴 목록 뒤의 글은 목록 밖');
eq(tree('# 가\n\nㅇ 둘\n① 셋\nㅇ 넷'), 'root:가(item:둘(item:셋) item:넷)', '차례에 없는 머리 글자는 한 수준 아래');
eq(tree('# 가\n\n**□ 굵게**\n이어 쓴 줄\nㅇ 둘'), 'root:가(item:굵게 이어 쓴 줄(item:둘))', '굵게 감싼 머리 글자와 이어 쓴 줄');

// 표 · 그림 · 차트 · 코드 · 수식
const T = '| 분기 | 평균 |\n|---|---|\n| 1 | 2 |';
eq(tree(`# 가\n\n표 1. 가격\n\n${T}\n\n자료: 기관 (2026)\n\n글`), 'root:가(table:표 1. 가격 para:글)', '표의 캡션과 자료 줄');
eq(spans(`# 가\n\n표 1. 가격\n\n${T}\n\n자료: 기관 (2026)\n\n글`), 'r1-1 t3-9 p11-11', '표의 줄은 캡션부터 자료까지');
eq(tree(`# 가\n\n표 1. 가격\n${T}`), 'root:가(table:표 1. 가격)', '캡션에 붙여 쓴 표');
eq(tree(`# 가\n\n${T}`), 'root:가(table:분기 · 평균)', '캡션 없는 표는 머리행');
eq(tree(`# 가\n\n${T}\n\n표 1. 아래 캡션\n\n글`), 'root:가(table:표 1. 아래 캡션 para:글)', '아래에 쓴 캡션');
eq(tree(`# 가\n\n${T}\n\n표 1. 다음 것\n\n${T}`), 'root:가(table:분기 · 평균 table:표 1. 다음 것)', '다음 표가 있으면 다음 표의 캡션');
eq(tree('# 가\n\n표 1. 표가 없는 캡션\n\n글'), 'root:가(para:표 1. 표가 없는 캡션 para:글)', '표를 만나지 못한 캡션은 글');
eq(tree('# 가\n\n그림 1. 추이\n\n```vega-lite\n{"title": "x"}\n```\n\n자료: 기관'), 'root:가(chart:그림 1. 추이)', '차트');
eq(tree('# 가\n\n```vega-lite\n{"title": {"text": "가격 추이"}}\n```'), 'root:가(chart:가격 추이)', '캡션 없는 차트는 차트의 제목');
eq(tree('# 가\n\n```mermaid\nflowchart LR\n```\n\n```python\nprint(1)\n```'), 'root:가(diagram: code:print(1))', '도해와 코드');
eq(tree('# 가\n\n![설명](그림/a.png)\n\n![](b/c.png "x")'), 'root:가(figure:설명 figure:c.png)', '그림');
eq(tree('# 가\n\n$$\nx = 1\n$$\n\n```math\ny\n```\n\n\\[ z \\]\n\n$$w$$').replace(/\s+/g, ' '), 'root:가(math:x = 1 math:y math:z math:w)', '수식');
eq(tree('# 가\n\n```\n# 제목 아님\n- 항목 아님\n```\n\n글'), 'root:가(code:# 제목 아님 para:글)', '코드 안의 제목·목록은 읽지 않는다');

// 강조글 · 박스글 · 각주 · 뺄 것
eq(tree('# 가\n\n> [!NOTE]\n> 참고할 글.\n>\n> 둘째 문단\n\n> 인용'), 'root:가(box:참고할 글. quote:인용)', '강조글과 인용');
eq(tree('# 가\n\n<!-- box -->\n**박스 1. 규칙**\n\n- 하나\n\n글\n\n<!-- /box -->\n\n뒤'), 'root:가(textbox:박스 1. 규칙(item:하나 para:글) para:뒤)', '박스글');
eq(tree('# 가\n\n<!-- box -->\n글만\n<!-- /box -->\n\n## 나'), 'root:가(textbox:(para:글만) head:나)', '제목 없는 박스글');
eq(tree('# 가\n\n<!-- box -->\n글\n\n## 나\n\n글2'), 'root:가(textbox:(para:글) head:나(para:글2))', '닫지 않은 박스글');
eq(tree('# 가\n\n글[^1]\n\n[^1]: 각주 글\n[^2]: 또\n\n## 나'), 'root:가(para:글 head:나 notes:)', '각주는 맨 끝에 하나로');
eq(docTree(['글[^1]', '', '[^1]: 하나', '[^2]: 둘']).children.at(-1).count, 2, '각주의 수');
eq(JSON.stringify(docTree(['글[^나] `[^가]` 글[^없음][^가][^나]', '', '[^가]: 하나', '[^나]: 둘']).children.at(-1).refs), '{"나":1,"가":2}', '각주의 번호는 본문에 나온 차례');
eq(tree('# 가\n\n> [!WARNING] 값의 기준\n> 종가 기준이다.\n\n> [!TIP] 한 줄뿐'), 'root:가(box:종가 기준이다. box:한 줄뿐)', '강조글의 제목 줄은 따로');
eq(docTree(['> [!WARNING] 값의 기준', '> 종가 기준이다.']).children[0].lead, '값의 기준', '강조글의 제목 줄');
eq(tree('# 가\n\n글이다\n---\n\n아래 글\n\n### 나'), 'root:가(head:글이다(para:아래 글 head:나))', '글 바로 아래의 --- 는 제목 (문서가 그리는 대로)');
eq(tree('제목\n===\n\n글\n\n---\n\n끝'), 'root:(head:제목(para:글 para:끝))', '=== 도 제목, 빈 줄을 둔 --- 는 가로줄');
eq(tree('- 항목\n---\n\n글'), 'root:(item:항목 para:글)', '목록 아래의 --- 는 가로줄');
eq(tree('# 가\n\n[목차]\n\n---\n\n<!-- 주석 -->\n\n<div style="page-break-after: always;"></div>\n\n글'), 'root:가(para:글)', '목차·가로줄·주석·쪽 나눔');
eq(tree('# 가\n\n<!--\n여러 줄\n\n주석\n-->\n\n글'), 'root:가(para:글)', '여러 줄 주석');

// 줄 → 가지
const src = '# 가\n\n머리글\n\n## 나\n\n- 하나\n  - 둘\n\n표 1. 가격\n\n| a |\n|---|\n| 1 |\n\n자료: x\n\n## 다'.split('\n');
const root = docTree(src);
eq([1, 3, 4, 5, 6, 7, 8, 9, 10, 14, 16, 18].map((k) => nodeAtLine(root, k).kind[0] + nodeAtLine(root, k).a), ['r1', 'p3', 'p3', 'h5', 'h5', 'i7', 'i8', 'i8', 't10', 't10', 't10', 'h18'], '줄을 보여 주는 가지');
eq(root.children.map((c) => [c.a, c.end]), [[3, 3], [5, 16], [18, 18]], '하위 가지까지의 줄');

// 글
const cut = (s, opts) => { const r = runsOf(s, opts); return r.runs.map((x) => (x.note != null ? `^${x.note}` : x.tex != null ? `<${x.tex}>` : `${x.bold ? '*' : ''}${x.code ? '`' : ''}${x.s}`)).join('|') + (r.more ? '…' : ''); };
eq(cut('**굵게** 보통 `a*b*c` 끝'), '*굵게| 보통 |`a*b*c| 끝', '서식 조각');
eq(cut('첫 문장이다. 둘째 문장이다.', { sentence: true }), '첫 문장이다.…', '첫 문장');
eq(cut('값은 3.5배다. 뒤.', { sentence: true }), '값은 3.5배다.…', '소수점에서 끊지 않는다');
eq(cut('식 $P_t = 1.5 x$ 이다. 뒤.', { sentence: true }), '식 |<P_t = 1.5 x>| 이다.…', '수식은 조각 하나');
eq(cut('값은 $10,600에서 $11,400 사이다'), '값은 $10,600에서 $11,400 사이다', '달러는 수식이 아니다');
eq(cut('비율 \\(a/b\\) 는'), '비율 |<a/b>| 는', '\\( \\) 수식');
eq(cut('가 `<br>` 나<br>다[^3]'), '가 |`<br>| 나 다|^3', '코드 안의 태그는 글, 밖의 태그는 빼고 각주 표시는 번호의 조각으로');
eq(cut('<span style="color:#c00">빨간</span> 글 `<span>`'), '빨간 글 |`<span>', '모르는 span 은 글만, 코드 안은 그대로');
eq(cut('<mark class="note" id="x">칠한</mark> 글</mark>'), '칠한| 글', '모르는 속성의 mark 는 보통 형광펜');
eq(cut('첫 문장이다[^1]. 둘째 문장.', { sentence: true }), '첫 문장이다|^1|.…', '각주가 달린 첫 문장');
eq(cut('첫 문장이다.[^가] 둘째 문장.', { sentence: true }), '첫 문장이다.|^가…', '마침표 뒤의 각주는 첫 문장에 딸린다');
eq(cut('글뿐이다.[^1]', { sentence: true }), '글뿐이다.|^1', '각주만 남으면 줄인 것이 아니다');
eq(cut('가나다라 마바사아 자차카타', { max: 10 }), '가나다라 마바사아…', '낱말 사이에서 줄인다');
eq(cut('[글](경로.md) 과 [[표 1]]').startsWith('글 과'), true, '링크는 글만');
eq(['첫 문장. 둘.', '1. 하나다. 둘', '그림 vs. 표를 본다. 끝', '끝이 없는 글', '“따옴표다.” 뒤'].map((s) => s.slice(0, firstSentence(s))), ['첫 문장.', '1. 하나다.', '그림 vs. 표를 본다.', '끝이 없는 글', '“따옴표다.”'], '문장의 끝');

// 이름 — 다시 그려도 같은 가지
const k1 = keysOf(docTree('# 가\n\n## 나\n\n- 같은\n- 같은\n\n## 다\n\n- 같은'.split('\n')));
eq(new Set(k1).size, k1.length, '이름은 겹치지 않는다');
const k2 = keysOf(docTree('# 가\n\n## 새 절\n\n## 나\n\n- 같은\n- 같은\n\n## 다\n\n- 고친 글'.split('\n')));
eq(k1.filter((x) => !k2.includes(x)).length, 1, '절을 더하고 항목 하나를 고쳐도 나머지 이름은 그대로');

// 임의의 문서 — 글이 빠지거나 두 번 나오지 않고, 줄은 가지 하나에만 든다
let seed = 262;
const rnd = (k) => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return (seed >> 8) % k; };
let word = 0;
const w = () => { word += 1; return `w${word}`; };
const ind = (k) => ' '.repeat(k);
const BLOCKS = [
  () => [`${'#'.repeat(1 + rnd(4))} ${w()}`],
  () => [`${w()} ${w()}. ${w()}`, ...(rnd(2) ? [w()] : [])],
  () => { const out = []; let d = 0; for (let i = 0, k = 1 + rnd(6); i < k; i++) { d = Math.min(d + rnd(2), i ? 3 : 0) - (rnd(3) ? 0 : rnd(d + 1)); d = Math.max(0, d); out.push(`${ind(d * 2)}- ${w()}`); if (!rnd(4)) out.push(`${ind(d * 2 + 2)}${w()}`); if (!rnd(5)) out.push('', `${ind(d * 2 + 2)}${w()}`); } return out; },
  () => Array.from({ length: 1 + rnd(4) }, (_, i) => `${i + 1}. ${w()}`),
  () => Array.from({ length: 1 + rnd(5) }, (_, i) => `${i ? '□ㅇ-·①'[rnd(5)] : '□ㅇ·'[rnd(3)]} ${w()}`),
  () => [...(rnd(2) ? [`표 1. ${w()}`, ...(rnd(2) ? [''] : [])] : []), `| ${w()} |`, '|---|', `| ${w()} |`, ...(rnd(2) ? ['', `자료: ${w()}`] : [])],
  () => [...(rnd(2) ? [`그림 1. ${w()}`, ''] : []), '```vega-lite', `{"a": "${w()}"}`, '```'],
  () => ['```', `# ${w()}`, '', `- ${w()}`, ...(rnd(6) ? ['```'] : [])],
  () => ['> [!NOTE]', `> ${w()}`, '>', `> ${w()}`],
  () => [`> ${w()}`, ...(rnd(2) ? [`> - ${w()}`] : [])],
  () => ['<!-- box -->', ...(rnd(2) ? [`**박스 1. ${w()}**`] : []), '', w(), '', `- ${w()}`, ...(rnd(5) ? ['<!-- /box -->'] : [])],
  () => [`<!-- ${rnd(2) ? 'x' : 'y'} -->`],
  () => ['---'],
  () => [`[^${1 + rnd(3)}]: ${w()}`],
  () => ['$$', 'x', '$$'],
  () => [`![${w()}](a.png)`],
  () => ['[목차]'],
  () => [`표 2. ${w()}`],
];
const problems = [];
let runs = 0;
for (let d = 0; d < (globalThis.TREE_FUZZ_DOCS ?? 600); d++) {
  const lines = rnd(3) ? [`# ${w()}`, ''] : [];
  for (let k = 0, all = 1 + rnd(9); k < all; k++) lines.push(...BLOCKS[rnd(BLOCKS.length)](), ...(rnd(8) ? [''] : []));
  runs += 1;
  let r;
  const doc = lines.join('\n');
  try { r = docTree(lines, { name: 'NAME' }); } catch (e) { problems.push(`오류 ${e.message}\n${doc}`); continue; }
  const all = flatten(r).map((x) => x.node);
  const owner = new Map();
  let bad = '';
  let last = 0;
  for (const x of all) {
    if (x.kind === 'root' && !x.a) continue;
    if (x.kind === 'notes') continue;
    if (x.a > x.b || x.a < 1 || x.b > lines.length) bad ||= `줄이 어긋남 ${x.kind} ${x.a}-${x.b}`;
    if (x.a <= last) bad ||= `차례가 어긋남 ${x.kind} ${x.a}-${x.b} (앞 ${last})`;
    if (x.kind !== 'root') last = x.a;   // 제목 앞에도 글이 있을 수 있다
    for (let k = x.a; k <= x.b; k++) {
      if (owner.has(k)) bad ||= `${k}행이 두 가지에 — ${owner.get(k).kind}·${x.kind}`;
      owner.set(k, x);
    }
    if (x.children.some((c) => c.kind !== 'notes' && (c.a <= x.a && x.kind !== 'root' || c.end > x.end))) bad ||= `하위 가지의 줄이 밖에 ${x.kind} ${x.a}`;
  }
  let note = false;   // 각주와 그 이어 쓴 줄은 가지 하나(notes)에 모인다
  lines.forEach((s, i) => {
    note = /^\[\^/.test(s) || (note && !!s.trim() && !owner.has(i + 1));
    const words = s.match(/w\d+/g);
    if (words && !owner.has(i + 1) && !note) bad ||= `${i + 1}행의 글이 빠짐: ${s}`;
  });
  // 글로 보이는 가지의 낱말은 한 번씩만
  const texts = all.flatMap((x) => `${x.caption ?? ''} ${['table', 'code', 'chart'].includes(x.kind) ? '' : x.text ?? ''}`.match(/w\d+/g) ?? []);
  if (new Set(texts).size !== texts.length) bad ||= '낱말이 두 번';
  for (const [k, x] of owner) if (nodeAtLine(r, k) !== x) bad ||= `${k}행의 가지가 다름`;
  const keys = keysOf(r);
  if (new Set(keys).size !== all.length) bad ||= '이름이 겹침';
  if (bad) problems.push(`${bad}\n${doc}\n→ ${show(r)}`);
}
return { n, fails, runs, problems: globalThis.TREE_ALL ? problems : problems.slice(0, 6) };
