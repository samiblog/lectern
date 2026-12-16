// 근거함의 글 (clipdata.js — D197): 쓰고 읽으면 그대로, 손으로 고친 파일, 합치기, 원문에서 찾기. rules_check.mjs 가 돌린다 (m: 모듈)
const fails = [];
let n = 0;
const eq = (name, got, want) => {
  n += 1;
  const a = JSON.stringify(got);
  const b = JSON.stringify(want);
  if (a !== b) fails.push(`${name}: ${a} ≠ ${b}`);
};
const clip = (o = {}) => ({ id: 'c1', path: 'a/b.md', lines: [3, 5], kind: 'table', name: '표 1', label: '표 1. 구리', text: '| a |\n|---|\n| 1 |', notes: '', plain: false, at: '2026-11-25', title: '', memo: '', extra: {}, ...o });
const box = (items, o = {}) => ({ title: '구리 전망', note: '', items, research: '', ...o });   // research: 리서치 지도 (D220 — 없으면 분류 전)
const round = (b) => m.parseBox(m.writeBox(b));

for (const [name, b] of Object.entries({
  '빈 근거함': box([]),
  '제목이 없는 근거함': box([clip()], { title: '' }),
  '설명 여러 줄': box([clip()], { note: '질문 하나\n\n- 가\n- 나' }),
  '조각 하나': box([clip()]),
  '제목과 메모': box([clip({ title: '재고가 줄었다', memo: '왜?\n\n둘째 문단' })]),
  '메모가 ## 로 시작': box([clip({ memo: '## 제목처럼\n글' })]),
  '메모가 ## 만': box([clip({ memo: '##' })]),
  '메모가 # 으로 시작': box([clip({ memo: '# 큰 제목' })]),
  '각주': box([clip({ text: '글[^1]', notes: '[^1]: 주\n    이어진 줄' })]),
  '고른 글': box([clip({ plain: true, text: '보이는 글', kind: 'text' })]),
  '출처 없음': box([clip({ path: '', lines: null, at: '' })]),
  '줄 하나': box([clip({ lines: [7, 7] })]),
  '빈칸·따옴표·-->': box([clip({ path: "가 나/'다' (라).md", label: 'x --> y <b> "z" 100% &amp;' })]),
  '글 안의 같은 표시': box([clip({ text: '<!-- lectern-clip id=x -->\n<!-- lectern-clip-text -->\n  <!-- /lectern-clip -->\n<!-- \\lectern-clip-notes -->\n<!-- lectern-clips: -->' })]),
  '메모 안의 같은 표시': box([clip({ memo: '<!-- /lectern-clip -->\n글' })]),
  '설명 안의 같은 표시': box([clip()], { note: '<!-- lectern-clip -->' }),
  '앞뒤 빈 줄·들여쓰기가 있는 글': box([clip({ text: '\n    들여 쓴 코드\n\n끝' })]),
  '빈 글': box([clip({ text: '' })]),
  '코드 울타리': box([clip({ text: '```md\n# 제목\n```' })]),
  '모르는 값': box([clip({ extra: { tag: '가,나', kindof: 'fact' } })]),
  '여럿': box([clip(), clip({ id: 'c2', title: '둘' }), clip({ id: 'c3', memo: '셋' })]),
  '잘린 그림 글자': box([clip({ label: '가\ud83d' })]),
  '구분·확인 (D237)': box([clip({ type: 'fact', ok: '2026-12-16' }), clip({ id: 'c2', type: 'assume' }), clip({ id: 'c3', ok: '2026-12-01' })]),
})) {
  const want = JSON.parse(JSON.stringify(b));
  for (const c of want.items) if (/\ud83d$/.test(c.label)) c.label = '가\ufffd';
  eq(name, round(b), want);
  eq(`${name} (두 번)`, m.writeBox(round(b)), m.writeBox(round(round(b))));
}
eq('CRLF 파일', m.parseBox(m.writeBox(box([clip({ memo: '가\n나' })])).replace(/\n/g, '\r\n')), box([clip({ memo: '가\n나' })]));
eq('모르는 구분·날짜가 아닌 확인은 버린다 (D237)', m.parseBox('<!-- lectern-clip id=a type=guess ok=yes -->\n<!-- lectern-clip-text -->\n글\n<!-- /lectern-clip -->').items.map((c) => [c.type, c.ok, c.extra]), [[undefined, undefined, {}]]);
eq('구분·확인은 머리 줄에', m.writeBox(box([clip({ type: 'interp', ok: '2026-12-16' })])).includes('at=2026-11-25 type=interp ok=2026-12-16 -->'), true);
eq('BOM', m.parseBox(`\ufeff${m.writeBox(box([clip()]))}`).title, '구리 전망');
// 손으로 쓴 파일
const hand = m.parseBox('# 손으로\n\n설명\n\n<!-- lectern-clip path=a.md line=2 -->\n## 제목\n메모\n<!-- lectern-clip-text -->\n글\n<!-- /lectern-clip -->\n\n사이에 쓴 글\n\n<!-- lectern-clip id=q -->\n끝 표시가 없음\n<!-- lectern-clip-text -->\n열린 글');
eq('손: 제목·설명', [hand.title, hand.note], ['손으로', '설명']);
eq('손: 조각 셋', hand.items.map((c) => [c.title, c.memo, c.text, c.path, c.lines]), [['제목', '메모', '글', 'a.md', [2, 2]], ['', '', '사이에 쓴 글', '', null], ['', '끝 표시가 없음', '열린 글', '', null]]);
eq('손: id 가 저절로', hand.items.map((c) => !!c.id && typeof c.id), ['string', 'string', 'string']);
eq('손: 겹친 id', new Set(m.parseBox('<!-- lectern-clip id=a -->\n<!-- /lectern-clip -->\n<!-- lectern-clip id=a -->\n<!-- /lectern-clip -->\n<!-- lectern-clip id=x1 -->').items.map((c) => c.id)).size, 3);
eq('보통 Markdown', m.parseBox('그냥 글').note, '그냥 글');
eq('빈 파일', m.parseBox(''), { title: '', note: '', items: [], research: '' });

// 리서치와의 짝 (D220): 머리 줄 하나 — 쓰고 읽으면 그대로, 안전한 경로만, 조각 사이의 같은 줄은 글로 (합치기는 아래 marks 뒤에)
eq('리서치 줄 — 쓰고 읽기', round(box([clip()], { research: '리서치/수출 보고.md' })), box([clip()], { research: '리서치/수출 보고.md' }));
eq('리서치 줄은 머리에 하나 — 경로는 %인코딩', m.writeBox(box([], { research: '리서치/수출 보고.md' })).split('\n').slice(0, 4),
  ['<!-- lectern-clips: read and written by Lectern, safe to edit by hand. Relative paths in a piece are relative to its source document (path=) -->', '<!-- lectern-research path=%EB%A6%AC%EC%84%9C%EC%B9%98%2F%EC%88%98%EC%B6%9C%20%EB%B3%B4%EA%B3%A0.md -->', '', '# 구리 전망']);
eq('리서치가 없으면 줄도 없다', m.writeBox(box([])).includes('lectern-research'), false);
eq('밖을 가리키는 리서치 줄은 버린다', m.parseBox('<!-- lectern-research path=..%2F..%2Fx.md -->\n# 제목\n').research, '');
eq('손으로 쓴 리서치 줄도 (%인코딩 없이)', m.parseBox('<!-- lectern-research path=a.md -->\n# 제목\n').research, 'a.md');
eq('조각 사이의 리서치 줄은 리서치가 아니다', m.parseBox('# 제목\n\n<!-- lectern-clip id=c1 -->\n글\n<!-- lectern-clip-text -->\n원문\n<!-- /lectern-clip -->\n<!-- lectern-research path=b.md -->\n').research, '');
// 밖에서 고친 경로는 믿지 않는다
for (const bad of ['../x.md', 'a/../../x.md', '/etc/x', '\\\\server\\share\\x.md', 'C:/x.md', 'a\\b.md', 'http://x/y.md', './a.md', 'a//b.md', 'a\u0000.md']) eq(`경로 ${bad}`, m.safePath(bad), '');
for (const ok of ['a.md', '가 나/다.md', 'a/.b/c.md', 'a..b/c.md']) eq(`경로 ${ok}`, m.safePath(ok), ok);

// 합치기
const ids = (b) => b.items.map((c) => c.id).join('');
const of = (s, o = {}) => ({ title: 't', note: '', items: [...s].map((id) => clip({ id, ...(o[id] || {}) })) });
const marks = (o = {}) => ({ touched: new Set(o.touched || ''), removed: new Set(o.removed || ''), head: !!o.head, order: !!o.order });
eq('합치기: 내가 붙였으면 내 것 (D220)', m.mergeBox(box([], { research: 'a.md' }), box([], { research: '' }), marks({ head: true })).research, 'a.md');
eq('합치기: 고치지 않았으면 파일의 것 (D220)', m.mergeBox(box([], { research: 'a.md' }), box([], { research: 'b.md' }), marks({})).research, 'b.md');
eq('합치기: 내가 더한 것은 앞 조각 뒤에', ids(m.mergeBox(of('abN'), of('abX'), marks({ touched: 'N' }))), 'abNX');
eq('합치기: 맨 앞에 더한 것', ids(m.mergeBox(of('Nab'), of('ab'), marks({ touched: 'N' }))), 'Nab');
eq('합치기: 내가 뺀 것', ids(m.mergeBox(of('ac'), of('abcX'), marks({ removed: 'b' }))), 'acX');
eq('합치기: 밖에서 뺀 것은 그대로', ids(m.mergeBox(of('abc'), of('ac'), marks())), 'ac');
eq('합치기: 밖에서 뺐어도 내가 고친 것은 남는다', ids(m.mergeBox(of('abc'), of('ac'), marks({ touched: 'b' }))), 'abc');
eq('합치기: 고친 것은 내 것', m.mergeBox(of('a', { a: { memo: '내' } }), of('a', { a: { memo: '밖' } }), marks({ touched: 'a' })).items[0].memo, '내');
eq('합치기: 안 고친 것은 파일의 것', m.mergeBox(of('a', { a: { memo: '내' } }), of('a', { a: { memo: '밖' } }), marks()).items[0].memo, '밖');
eq('합치기: 차례', ids(m.mergeBox(of('cab'), of('abcX'), marks({ order: true }))), 'cXab');
eq('합치기: 차례(모르는 것이 맨 앞)', ids(m.mergeBox(of('ba'), of('Xab'), marks({ order: true }))), 'Xba');
eq('합치기: 제목은 고쳤을 때만', [m.mergeBox({ ...of(''), title: '내' }, { ...of(''), title: '밖' }, marks()).title, m.mergeBox({ ...of(''), title: '내' }, { ...of(''), title: '밖' }, marks({ head: true })).title], ['밖', '내']);

// 원문에서 찾기
const src = ['# 문서', '', '| a |', '|---|', '| 1 |', '', '끝'];
eq('찾기: 그대로', m.findPiece(src, clip()), { state: 'same', lines: [3, 5] });
eq('찾기: 옮겨짐', m.findPiece(['앞', '', ...src], clip()), { state: 'moved', lines: [5, 7] });
eq('찾기: 바뀜', m.findPiece(src.map((s) => s.replace('1', '2')), clip()), { state: 'changed' });
eq('찾기: 들여쓰기를 걷은 것', m.findPiece(['  - 가', '    - 나'], clip({ text: '- 가\n  - 나', lines: [1, 2] })).state, 'same');
eq('찾기: 문서가 짧아짐', m.findPiece(['한 줄'], clip()).state, 'changed');
eq('찾기: 같은 글이 둘이면 가까운 곳', m.findPiece(['x', '글', 'x', 'x', 'x', '글'], clip({ text: '글', lines: [5, 5] })).lines, [6, 6]);

// 임의의 글 — 쓰고 읽으면 그대로
const problems = [];
let seed = 7;
const rnd = (k) => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed % k; };
const BITS = ['글', ' ', '\n', '\n\n', '## ', '# ', '<!-- ', ' -->', 'lectern-clip', '-text', '/', '\\', '<!-- lectern-clip-text -->', '<!-- /lectern-clip -->', '<!-- lectern-clip id=c9 -->', '| a |', '```', '\t', '%', '=', '😀', '[^1]'];
const text = (k) => Array.from({ length: rnd(k) }, () => BITS[rnd(BITS.length)]).join('');
const runs = 4000;
for (let i = 0; i < runs; i += 1) {
  const one = (id) => clip({ id, text: text(14), notes: rnd(3) ? '' : text(6).replace(/^\n+/, ''), title: text(4).replace(/\s+/g, ' ').trim(), memo: text(10).trim(), label: text(6) });
  const b = box(Array.from({ length: rnd(4) }, (_, k) => one(`c${k}`)), { note: text(8).trim(), title: text(4).replace(/\s+/g, ' ').trim() });
  const got = round(b);
  if (JSON.stringify(got) !== JSON.stringify(b)) problems.push(`${JSON.stringify(b)} → ${JSON.stringify(got)}`);
}
return { fails, n, problems, runs };
