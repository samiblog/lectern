// 다시 보내기의 임의 시험 (S5) — 파일을 고쳐 쓰는 계산이라 임의의 문서로 본다: 고른 표·차트의 줄 밖은 한 글자도 바뀌지 않고, 바꾼 뒤에는 모두 '그대로' 다.
const { exhibitsIn, sourcesIn, withSources, judge, edited, renewAll, unlink, levelAt } = m;
let seed = 20261222;
const rnd = (k) => { seed = (Math.imul(seed, 1103515245) + 12345) >>> 0; return (seed >>> 8) % k; };
const pick = (a) => a[rnd(a.length)];
const problems = [];
const runs = globalThis.SOURCE_FUZZ_DOCS || 1500;
const num = () => (rnd(100000) / 10 ** rnd(5)).toString();
const FILLER = ['글이다.', '- 항목', '> [!NOTE]\n> 강조', '표 9. 떠 있는 캡션', '자료: 떠 있는 자료', '```text\n| a |\n|---|\n자료: 코드 안\n```', '| 딴 | 표 |\n|---|---|\n| 1 | 2 |', '## 절', '<!-- box -->\n\n글\n\n<!-- /box -->', '~~~\n닫힘\n~~~', '1. 하나\n2. 둘', '$$\nx\n$$', '---', '    들여쓴 코드'];

const table = (rows, cols, v) => [`| ${Array.from({ length: cols }, (_, j) => `열${j}`).join(' | ')} |`, `|${'---|'.repeat(cols)}`,
  ...Array.from({ length: rows }, (_, i) => `| ${Array.from({ length: cols }, (_, j) => (j ? v() : `행${i}`)).join(' | ')} |`)].join('\n');
const chart = (v) => `\`\`\`vega-lite\n{"data": {"values": [${v()}, ${v()}]},\n "mark": "line"}\n\`\`\``;
/** 같은 모양의 결과를 값만 달리 두 번 */
function results() {
  const shape = Array.from({ length: 1 + rnd(4) }, (_, i) => ({ chart: !rnd(3), rows: 1 + rnd(4), cols: 1 + rnd(4), title: `결과 ${i} (표본 ${1980 + rnd(9)}~2024)`, note: !rnd(4), cap: !!rnd(6) }));
  const draw = () => ['# 결과 — 가.equion', '', ...shape.flatMap((s, i) => [`## ${i}`, '', ...(s.cap ? [`${s.chart ? '그림' : '표'} ${i + 1}. ${s.title}`, ''] : []), s.chart ? chart(num) : table(s.rows, s.cols, num), '', ...(s.note ? ['주: 잠정치', ''] : []), ...(rnd(2) ? ['덧붙인 글.', ''] : [])])].join('\n');
  const more = shape.every((s) => s.cap) && !rnd(2);   // 다시 보니 표가 더 생겼다 — 순번이 밀려도 제 표를 찾아야 한다
  const late = draw();
  return [draw(), more ? late.split(/\n(?=## )/).flatMap((x, i) => (i && !rnd(3) ? [`## 덧 ${i}\n\n표 9. 덧붙은 것 ${i}\n\n${rnd(2) ? '| 딴 | 것 |\n|---|---|\n| 1 | 2 |' : table(2, 2, num)}\n`, x] : [x])).join('\n') : late];
}
const now = (md) => { const lines = md.split('\n'); return { lines, list: exhibitsIn(lines) }; };

for (let k = 0; k < runs && problems.length < 8; k += 1) {
  const say = (what) => problems.push(`문서 ${k}: ${what}`);
  const [was, is] = results();
  const count = now(was).list.length;
  const text = pick(['자료: 가.equion · x · 고친 차례 3', '자료: 저자 추정', 'Source: a.equion · revision 3']);
  const sent = withSources(was, { text, path: '가.equion', rev: 3, links: Array.from({ length: count }, (_, i) => ({ view: 'show x', item: i + 1 })) });
  let doc = [...Array.from({ length: rnd(4) }, () => pick(FILLER)), sent, ...Array.from({ length: rnd(4) }, () => pick(FILLER))].join('\n\n').split('\n');
  if (rnd(2)) doc = doc.map((s) => (/^\|(---\|)+$/.test(s) && rnd(2) ? s.replace(/---/g, '--:') : s === '```vega-lite' && rnd(2) ? '```vega-lite\n// 색: 3' : s)).join('\n').split('\n');
  const srcs = sourcesIn(doc);
  if (srcs.length !== count) { say(`이어진 것 ${srcs.length} ≠ ${count}`); continue; }
  if (srcs.some((s) => judge(s, now(was)) !== 'ok' || edited(s))) { say('보낸 그대로인데 낡음이나 손으로 고침'); continue; }
  const fresh = now(is);
  const picks = srcs.filter(() => rnd(3)).sort(() => rnd(3) - 1);
  if (!picks.length) continue;
  const { start, before, after } = renewAll(doc, picks.map((src) => ({ src, now: fresh, rev: 9 })));
  const end = start - 1 + before.length;
  if (doc.slice(start - 1, end).join('\n') !== before.join('\n')) { say('앞의 줄이 문서와 다르다'); continue; }
  const next = [...doc.slice(0, start - 1), ...after, ...doc.slice(end)];
  // 고른 것의 줄을 지우고 남은 글은 앞뒤가 같다
  const rest = (lines, list) => lines.filter((_, i) => !list.some((s) => s.from - 1 <= i && i < s.to)).join('\n');
  const chosen = new Set(picks.map((s) => srcs.indexOf(s)));   // 문서의 차례는 그대로다 (순번 item 은 바뀔 수 있다)
  const there = sourcesIn(next);
  if (there.length !== count) { say(`바꾼 뒤 이어진 것 ${there.length} ≠ ${count}`); continue; }
  if (rest(doc, picks) !== rest(next, there.filter((_, i) => chosen.has(i)))) { say('고르지 않은 줄이 바뀌었다'); continue; }
  for (const [i, s] of there.entries()) {
    if (chosen.has(i) ? judge(s, fresh) !== 'ok' || edited(s) || s.rev !== 9 : s.rev !== 3) { say(`바꾼 뒤의 상태 ${s.item}`); break; }
  }
  const back = there.map((s) => ({ src: s, now: now(was), rev: 3 }));
  const again = renewAll(next, back);
  const home = [...next.slice(0, again.start - 1), ...again.after, ...next.slice(again.start - 1 + again.before.length)];
  if (home.join('\n') !== doc.join('\n')) { say('옛 값으로 다시 보내면 처음과 같아야 한다'); continue; }
  if (unlink(doc[srcs[0].line - 1]) !== text) say('연결을 끊은 줄');
  if (levelAt(doc, rnd(doc.length + 2)) < 2) say('제목 단계');
}
return { problems, runs };
