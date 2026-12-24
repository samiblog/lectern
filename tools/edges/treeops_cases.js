// treeops.js 의 점검 (D264 — rules_check.mjs 가 돌린다, m: treeops.js). 끝에서 {n, fails, runs, problems} 를 돌려준다.
const { readTree, moveNode, shiftNode, removeNode, setText, addNode, textOf, kindOfNew } = m;
let n = 0;
const fails = [];
const eq = (got, want, name) => {
  n += 1;
  if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(`${name}: ${JSON.stringify(got)} ≠ ${JSON.stringify(want)}`);
};
const at = (lines, word) => readTree(lines).nodes.findIndex((x) => (x.caption ?? x.text ?? x.name ?? '').includes(word));
const out = (r) => r.error ?? r.lines.join('\n');
const move = (src, from, to, where) => { const l = src.split('\n'); return out(moveNode(l, at(l, from), at(l, to), where)); };
const shift = (src, word, dir) => { const l = src.split('\n'); return out(shiftNode(l, at(l, word), dir)); };
const del = (src, word) => { const l = src.split('\n'); return out(removeNode(l, at(l, word))); };
const text = (src, word, s) => { const l = src.split('\n'); return out(setText(l, at(l, word), s)); };
const add = (src, word, where, s = '새것') => { const l = src.split('\n'); return out(addNode(l, at(l, word), where, s)); };

// 옮기기 — 항목
const LIST = '# 가\n\n- 하나\n- 둘\n  - 둘하위\n- 셋';
eq(move(LIST, '셋', '하나', 'before'), '# 가\n\n- 셋\n- 하나\n- 둘\n  - 둘하위', '항목을 맨 앞으로');
eq(move(LIST, '둘', '셋', 'into'), '# 가\n\n- 하나\n- 셋\n  - 둘\n    - 둘하위', '항목을 하위로 — 제 하위도 함께');
eq(move(LIST, '둘하위', '하나', 'after'), '# 가\n\n- 하나\n- 둘하위\n- 둘\n- 셋', '하위 항목을 밖으로');
eq(move(LIST, '둘', '둘하위', 'into'), 'inside', '자기 하위로는');
eq(move(LIST, '셋', '둘', 'after'), 'same', '제자리');
eq(move(LIST, '하나', '가', 'into'), '# 가\n\n- 둘\n  - 둘하위\n- 셋\n- 하나', '문서 제목에 놓으면 끝으로');
eq(move('# 가\n\n1. 하나\n2. 둘\n3. 셋', '셋', '하나', 'before'), '# 가\n\n1. 셋\n2. 하나\n3. 둘', '번호 목록은 번호를 다시');
eq(move('# 가\n\n- [ ] 하나\n- [x] 둘', '둘', '하나', 'before'), '# 가\n\n- [x] 둘\n- [ ] 하나', '할 일의 체크가 따라간다');
eq(move('# 가\n\n- 하나\n\n- 둘\n\n- 셋', '셋', '하나', 'before'), '# 가\n\n- 셋\n\n- 하나\n\n- 둘', '띄어 쓴 목록은 띄운 채');

// 글머리 글자 (□ ○ - ·)
const MARKS = '# 가\n\n## 나\n\n□ 큰\n○ 작은\n\n## 다\n\n- 하나\n  - 둘';
eq(move(MARKS, '하나', '작은', 'after'), '# 가\n\n## 나\n\n□ 큰\n○ 작은\n○ 하나\n- 둘\n\n## 다', '- 목록의 항목을 □·○ 목록으로 — 하위는 다음 글자');
eq(move(MARKS, '작은', '하나', 'after'), '# 가\n\n## 나\n\n□ 큰\n\n## 다\n\n- 하나\n  - 둘\n- 작은', '○ 를 Markdown 목록으로');
eq(shift('# 가\n\n□ 큰\n\n○ 작은\n\n- 세부\n\n- 세부둘', '세부둘', 'out'), '# 가\n\n□ 큰\n\n○ 작은\n\n- 세부\n\n○ 세부둘', '레벨을 올리면 글머리 글자도');

// 옮기기 — 절과 덩어리
const SECTIONS = '# 가\n\n## 나\n\n글나\n\n### 나일\n\n글나일\n\n## 다\n\n글다\n\n[^1]: 각주';
eq(move(SECTIONS, '나', '다', 'into'), '# 가\n\n## 다\n\n글다\n\n### 나\n\n글나\n\n#### 나일\n\n글나일\n\n[^1]: 각주', '절을 다른 절 아래로 — 수준이 내려가고 각주는 끝에 남는다');
eq(move(SECTIONS, '다', '나', 'before'), '# 가\n\n## 다\n\n글다\n\n## 나\n\n글나\n\n### 나일\n\n글나일\n\n[^1]: 각주', '절을 앞으로');
eq(move('# 가\n\n## 나\n\n- 하나\n\n## 다\n\n글', '다', '하나', 'into'), 'section', '절은 항목 아래로 못 간다');
const TABLE = '# 가\n\n## 나\n\n글\n\n표 1. 값\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n자료: 곳\n\n## 다\n\n- 하나\n- 둘';
eq(move(TABLE, '값', '둘', 'after'), '# 가\n\n## 나\n\n글\n\n## 다\n\n- 하나\n- 둘\n\n표 1. 값\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n자료: 곳', '표는 캡션과 자료 줄까지');
eq(move(TABLE, '값', '하나', 'after'), 'split', '표를 목록 한가운데에는');
eq(move('# 가\n\n- 하나\n- 둘\n\n> [!NOTE]\n> 참고', '참고', '하나', 'before'), '# 가\n\n> [!NOTE]\n> 참고\n\n- 하나\n- 둘', '강조글을 목록 앞으로');
eq(move('# 가\n\n<!-- box -->\n**제목**\n\n문단하나\n\n- 하나\n- 둘\n<!-- /box -->', '문단하나', '둘', 'after'), '# 가\n\n<!-- box -->\n**제목**\n\n- 하나\n- 둘\n\n문단하나\n\n<!-- /box -->', '박스글 안에서 — 닫는 줄은 끝에');
eq(shift('가\n=\n\n나\n-\n\n글', '나', 'in'), 'first', '밑줄 제목 — 앞에 형제가 없다');
eq(move('가\n==\n\n나\n--\n\n글\n\n다\n--\n\n글이', '다', '나', 'before'), 'underline', '밑줄로 만든 제목은 옮기지 않는다');
eq(shift('가\n=\n\n- 하나\n- 둘', '하나', 'down'), '가\n=\n\n- 둘\n- 하나', '그 아래의 항목은 옮긴다');
eq(add('가\n=\n\n글하나', '글하나', 'after'), '가\n=\n\n글하나\n\n- 새것', '더하기도');

// 레벨과 차례
eq(shift(LIST, '셋', 'in'), '# 가\n\n- 하나\n- 둘\n  - 둘하위\n  - 셋', '안으로 — 앞 형제의 끝으로');
eq(shift(LIST, '하나', 'in'), 'first', '앞 형제가 없으면');
eq(shift(LIST, '둘하위', 'out'), '# 가\n\n- 하나\n- 둘\n- 둘하위\n- 셋', '밖으로 — 부모 바로 뒤');
eq(shift(LIST, '셋', 'out'), 'top', '더 바깥이 없다');
eq(shift(LIST, '하나', 'up'), 'edge', '더 위가 없다');
eq(shift(LIST, '하나', 'down'), '# 가\n\n- 둘\n  - 둘하위\n- 하나\n- 셋', '아래로 — 다음 형제의 하위를 지나');

// 지우기
eq(del(LIST, '둘'), '# 가\n\n- 하나\n- 셋', '하위까지 지운다');
eq(del(TABLE, '값'), '# 가\n\n## 나\n\n글\n\n## 다\n\n- 하나\n- 둘', '표는 덩어리로');
eq(del(SECTIONS, '다'), '# 가\n\n## 나\n\n글나\n\n### 나일\n\n글나일\n\n[^1]: 각주', '끝 절을 지워도 각주는 남는다');
eq(del(LIST, '가'), 'root', '문서 제목은');

// 글
eq(text(LIST, '둘', '둘 **굵게**'), '# 가\n\n- 하나\n- 둘 **굵게**\n  - 둘하위\n- 셋', '항목의 글');
eq(text('# 가\n\n## 나 ##\n\n글', '나', '새 제목'), '# 가\n\n## 새 제목 ##\n\n글', '제목의 닫는 # 은 남는다');
eq(text(LIST, '둘', '  '), 'empty', '빈 글로는');
eq(text('---\ntitle: x\n---\n\n# 가\n\n글', '가', '나'), '---\ntitle: x\n---\n\n# 나\n\n글', '머리 설정이 있는 문서의 제목');
{
  const l = TABLE.split('\n');
  eq([textOf(l, readTree(l).nodes[at(l, '값')]), textOf(l, readTree(l).nodes[at(l, '글')])?.text], [null, '글'], '표의 글은 여기서 고치지 않는다');
}

// 새 가지
eq(add(LIST, '둘', 'after'), '# 가\n\n- 하나\n- 둘\n  - 둘하위\n- 새것\n- 셋', '아래에 — 하위를 지나');
eq(add(LIST, '둘', 'before'), '# 가\n\n- 하나\n- 새것\n- 둘\n  - 둘하위\n- 셋', '위에');
eq(add(LIST, '셋', 'into'), '# 가\n\n- 하나\n- 둘\n  - 둘하위\n- 셋\n  - 새것', '하위에');
eq(add('# 가\n\n1. 하나\n2. 둘', '하나', 'after'), '# 가\n\n1. 하나\n2. 새것\n3. 둘', '번호 목록');
eq(add('# 가\n\n- [x] 하나', '하나', 'after'), '# 가\n\n- [x] 하나\n- [ ] 새것', '할 일 목록에는 빈 칸으로');
eq(add(SECTIONS, '나', 'after'), '# 가\n\n## 나\n\n글나\n\n### 나일\n\n글나일\n\n## 새것\n\n## 다\n\n글다\n\n[^1]: 각주', '절 아래에 새 절');
eq(add('# 가\n\n□ 큰\n\n○ 작은\n\n□ 둘째', '둘째', 'into'), '# 가\n\n□ 큰\n\n○ 작은\n\n□ 둘째\n\n○ 새것', '□ 의 하위는 ○ — 띄어 쓴 문서면 띄워서');
eq(add('# 가\n\n□ 큰\n\n○ 작은', '작은', 'after'), '# 가\n\n□ 큰\n\n○ 작은\n\n○ 새것', '형제가 하나뿐이어도 그 문서의 간격으로');
eq(add('# 가\n\n□ 큰\n○ 작은', '작은', 'after'), '# 가\n\n□ 큰\n○ 작은\n○ 새것', '붙여 쓴 문서면 붙여서');
eq(add('# 가\n\n글하나', '글하나', 'into'), 'leaf', '문단 아래에는');
eq(out(addNode([''], 0, 'into', '첫 절')), '## 첫 절\n', '빈 글의 첫 가지는 절');
eq(out(addNode('---\ntitle: x\n---\n'.split('\n'), 0, 'into', '첫 절')), '---\ntitle: x\n---\n\n## 첫 절\n', '머리 설정만 있는 글도 — 설정은 맨 앞에');
eq(out(setText([''], 0, '제목')), '# 제목\n', '제목 없는 글의 가운데를 고치면 제목이 생긴다');
eq(out(setText('---\ntitle: x\n---\n글이다'.split('\n'), 0, '제목')), '---\ntitle: x\n---\n\n# 제목\n\n글이다', '머리 설정 아래에');
eq(textOf('# 하나\n\n글\n\n# 둘'.split('\n'), readTree('# 하나\n\n글\n\n# 둘'.split('\n')).nodes[0]), null, '# 제목이 여럿이면 가운데는 고치지 않는다');
eq(['둘', '나', '글나'].map((w) => { const l = (w === '둘' ? LIST : SECTIONS).split('\n'); return kindOfNew(l, at(l, w), 'after'); }), ['item', 'head', 'item'], '새 가지가 무엇이 되는지');
eq(add('---\nmarp: true\n---\n\n# 가\n\n- 하나', '하나', 'after'), 'deck', '슬라이드는');

// 임의의 문서에 임의의 일 — 글이 사라지거나 늘지 않고, 두 줄씩 비지 않고, 번호표(map)가 맞는지
let seed = 264;
const rnd = (k) => {
  seed = (seed + 0x6D2B79F5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return Math.floor((((t ^ (t >>> 14)) >>> 0) / 4294967296) * k);
};
let id = 0;
const w = () => `${['구리', '재고', '값', '수요', '공급', '창고', '계약'][rnd(7)]}${id += 1}`;
const items = (d = 0) => Array.from({ length: 1 + rnd(3) }, () => [`${'  '.repeat(d)}- ${w()}`, ...(d < 2 && !rnd(3) ? items(d + 1) : [])]).flat();
const nums = () => Array.from({ length: 2 + rnd(3) }, (_, k) => [`${k + 1}. ${w()}`, ...(rnd(4) ? [] : [`   - ${w()}`])]).flat();
const marks = () => {
  const rows = [];
  for (let i = 0; i < 1 + rnd(2); i += 1) {
    rows.push(`□ ${w()}`);
    for (let j = 0; j < rnd(3); j += 1) {
      rows.push(`○ ${w()}`);
      if (!rnd(2)) rows.push(`- ${w()}`);
    }
  }
  return rnd(2) ? rows : rows.flatMap((x) => [x, '']).slice(0, -1);
};
const PARTS = [() => [`${w()} 문장이다.`], () => [`${w()} 첫 줄`, `${w()} 둘째 줄`], items, () => items(), nums, marks,
  () => Array.from({ length: 2 + rnd(2) }, () => [`- ${w()}`, '']).flat().slice(0, -1),
  () => [`표 1. ${w()}`, '', '| a | b |', '|---|---|', `| ${w()} | 1 |`, '', `자료: ${w()}`],
  () => ['> [!NOTE]', `> ${w()}`],
  () => ['<!-- box -->', `**${w()}**`, '', w(), '', ...items(), '<!-- /box -->'],
  () => ['```js', `x = '${w()}'`, '```'], () => ['<!-- 메모 -->', `${w()} 문단`]];
const make = () => {
  const rows = rnd(6) ? [] : ['---', 'title: 시험', '---', ''];
  if (rnd(8)) rows.push(`# ${w()}`, '');
  for (let i = 0; i < 1 + rnd(4); i += 1) {
    if (rnd(5)) rows.push(`${'#'.repeat(2 + rnd(2))} ${w()}`, '');
    for (let j = 0; j < 1 + rnd(3); j += 1) rows.push(...PARTS[rnd(PARTS.length)](0), '');
  }
  if (rnd(4)) rows.pop();
  else rows.push('[^1]: 각주');
  return rows;
};
const bag = (rows) => (rows.join(' ').match(/[가-힣A-Za-z]{2,}\d*/g) ?? []).sort().join();
const problems = [];
const runs = globalThis.TREE_FUZZ ?? 1500;
const real = globalThis.TREE_DOCS ?? [];   // 저장소의 문서들 [[이름, 줄들]] — 사람이 쓴 글에도
const each = globalThis.TREE_EACH ?? 5;
let done = 0;
for (let k = 0; k < runs + real.length * each; k += 1) {
  const [doc, lines] = k < runs ? ['', make()] : real[Math.floor((k - runs) / each)];
  const { nodes } = readTree(lines);
  const [a, b] = [rnd(nodes.length), rnd(nodes.length)];
  const op = ['move', 'shift', 'add', 'del', 'text'][rnd(5)];
  const how = op === 'shift' ? ['up', 'down', 'in', 'out'][rnd(4)] : ['before', 'after', 'into'][rnd(3)];
  const bad = (why) => problems.push(`${why} — ${op} ${a} ${b} ${how}\n${doc || lines.join('\n')}`);
  try {
    const r = op === 'move' ? moveNode(lines, a, b, how) : op === 'shift' ? shiftNode(lines, a, how) : op === 'add' ? addNode(lines, a, how, '새글999') : op === 'del' ? removeNode(lines, a) : setText(lines, a, '새글999');
    if (r.error) continue;
    done += 1;
    const back = readTree(r.lines).nodes;
    if (['move', 'shift'].includes(op) && bag(lines) !== bag(r.lines)) bad('글이 달라졌다');
    if (op === 'add' && bag([...lines, '새글999']) !== bag(r.lines)) bad('새 글 말고도 달라졌다');
    if (!doc && /\n\n\n/.test(r.lines.join('\n'))) bad('빈 줄이 겹쳤다');
    if (lines[0] === '---' && r.lines.slice(0, 3).join() !== lines.slice(0, 3).join()) bad('머리 설정이 달라졌다');
    if ([...r.map].some(([o, x]) => nodes[o].kind !== back[x]?.kind)) bad('번호표가 틀렸다');
    if (op !== 'del' && r.at !== 0 && back[r.at]?.a !== r.line) bad('고를 줄이 틀렸다');
  } catch (e) {
    bad(`오류 ${e.message}`);
  }
}
if (done < runs * 0.4) problems.push(`한 일이 너무 적다 (${done}/${runs})`);
return { n, fails, runs: runs + real.length * each, problems };
