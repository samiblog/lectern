// 사용설명서의 분석 장 (S2 · 옛 D253) — 첫 쪽은 Studio 의 것, 그 아래 11.1 부터는 지금 쓰는 equion 이 함께 낸 쪽이다 (docs 요청).
// equion 을 올리면 이 장도 그 판의 기능과 화면으로 바뀐다. 쪽을 받는 때와 끼우는 일은 코어의 help.js 가 한다 (addChapter).

import { S } from '/static/js/store.js';
import { getJSON } from '/static/js/api.js';
import { t, LANG } from '/static/js/i18n.js';
import { call } from './engine.js';

const NUM = '11';

/** equion 이 낸 문서의 묶음 — 'chapter' 화면에서 · 'guide' 따라하기 · 'manual' 사용설명서 */
const GROUPS = ['chapter', 'guide', 'manual'];
/** Studio 의 화면으로 쓰인 글을 내는 첫 equion — 그 전의 글은 옛 자리 이름으로 적혀 있어 쪽 머리에 알린다 */
const STUDIO_TEXT = [0, 13];
const oldText = (v) => { const [a = 0, b = 0] = String(v || '').split('.').map(Number); return a < STUDIO_TEXT[0] || (a === STUDIO_TEXT[0] && b < STUDIO_TEXT[1]); };
/** 제목과 '> 요약' 다음에 알림 한 줄을 끼운다 */
const withNote = (text, note) => text.replace(/^(#[^\n]*\n+(?:>[^\n]*\n)+)/, (head) => `${head}\n> [!NOTE]\n> ${note}\n`);
const groupOf = (d) => (GROUPS.includes(d.group) ? d.group : 'manual');

/**
 * 묶음 차례로 번호를 붙인다: 'chapter' 는 쪽마다 11.N, 다른 묶음은 첫 쪽(그 묶음의 차례)이 11.N 이고 나머지가 그 아래 11.N.M.
 * 이름이 설명서의 문서와 겹치거나 모양이 다른 것은 뺀다
 */
function chapterDocs(list, have) {
  const ok = list.filter((d) => d && typeof d.file === 'string' && /^[A-Za-z][\w.-]*\.md$/.test(d.file) && !have.has(d.file) && typeof d.text === 'string');
  const out = [];
  let n = 0;
  for (const g of GROUPS) {
    const ds = ok.filter((d) => groupOf(d) === g);
    if (!ds.length) continue;
    const add = (d, num) => out.push({ file: d.file, title: String(d.title || d.file), text: d.text, num });
    if (g === 'chapter') { for (const d of ds) { n += 1; add(d, `${NUM}.${n}`); } continue; }
    n += 1;
    const head = `${NUM}.${n}`;
    add(ds[0], head);
    ds.slice(1).forEach((d, i) => add(d, `${head}.${i + 1}`));
  }
  return out;
}

/** 장의 쪽들 — {docs, head, note} (note: 쪽이 없는 까닭 — 장의 첫 쪽에 보인다) */
async function load(have) {
  const none = (note) => ({ docs: [], head: '', note });
  if (!S.tab) return none(t('폴더를 열면 이 아래에 equion 의 설명서가 이어집니다.'));
  const st = await getJSON('/api/equion/status').catch(() => null);
  if (!st?.ready) return none(st?.problem || t('equion 을 쓸 수 없어 설명서를 읽지 못했습니다.'));
  try {
    const r = await call(S.tab, 'docs');
    const old = oldText(st.version) ? t('이 쪽은 equion {v} 의 글이라 Studio 가 나오기 전의 화면으로 적혀 있습니다 — 자리 이름은 [분석](11-분석.md) 의 표로 바꿔 읽습니다.', { v: st.version || '' }) : '';
    const docs = chapterDocs(Array.isArray(r?.docs) ? r.docs : [], have).map((d) => (old && groupOf(r.docs.find((x) => x.file === d.file)) !== 'manual' ? { ...d, text: withNote(d.text, old) } : d));
    return docs.length ? { docs, head: t('equion {v} 이 낸 쪽입니다.', { v: st.version || '' }), note: '' } : none(t('이 equion 은 설명서를 내지 않습니다.'));
  } catch (e) {
    return none(t('equion 의 설명서를 읽지 못했습니다: {error}', { error: /** @type {any} */ (e).message }));
  }
}

export function chapter() {
  const file = LANG === 'en' ? '11-analysis.en.md' : '11-분석.md';   // i18n-ok (파일 이름)
  return { num: NUM, page: { file, title: t('분석'), url: `/ext/manual/${encodeURIComponent(file)}` }, slot: '<!-- 분석 쪽 -->', load };   // i18n-ok (자리 표시)
}
