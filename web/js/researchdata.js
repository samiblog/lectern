// 리서치 지도 (D219)의 계산 — 화면(research.js) 없이 돌아가는 것만: 거꾸로 연결, 연결된 것의 목록, 빈 곳, 요청 글에 넣을 경로.
// DOM·store 를 쓰지 않는다 (tools/rules_check.mjs 가 Node 에서 tools/edges/research_cases.js 로 시험한다).
// 지도 하나는 GET /api/research 의 것 — {path, title, question, mtime, heads, links: [{line, text, path?, exists, dir, mtime, clips, outside}], gaps}.

/** 지도가 가리키는 프로젝트 안의 것 — 경로마다 한 번, 처음 나온 차례 (밖·숨김은 뺀다) */
export function linksOf(map) {
  const seen = new Set();
  const out = [];
  for (const l of map?.links || []) {
    if (l.outside || l.path == null || seen.has(l.path)) continue;
    seen.add(l.path);
    out.push(l);
  }
  return out;
}

/** 그 경로를 가리키는 지도들 — [{map, line}] (지도 자신은 빼고, 한 지도는 한 번 — 처음 가리킨 줄). 리서치는 문서를 소유하지 않는다: 여럿일 수 있다 */
export function backlinksOf(maps, path) {
  const out = [];
  for (const m of maps || []) {
    if (m.error || m.path === path) continue;
    const hit = (m.links || []).find((l) => !l.outside && l.path === path);
    if (hit) out.push({ map: m, line: hit.line });
  }
  return out;
}

/** 요청 글에 넣을 '@경로' 들 — 있는 것만, 지도에 나온 차례. 폴더도 (@폴더) */
export const atPaths = (map) => linksOf(map).filter((l) => l.exists).map((l) => `@${l.path}`);

/**
 * 지도의 빈 곳을 보일 차례로 — [{code, n?, line?}]. code: question·criteria·links·missing·newer·unlinked·answer·noanswer·outside.
 * 틀을 강제하지 않는다: 하위 질문·답 절이 없으면 그 안의 것은 말하지 않고, 답 절이 없는 것은 '아직' 으로만 (noanswer).
 */
export function gapsOf(map) {
  const g = map?.gaps;
  if (!g) return [];
  const out = [];
  if (g.question) out.push({ code: 'question' });
  if (g.criteria) out.push({ code: 'criteria' });
  if (g.links) out.push({ code: 'links' });
  if (g.missing) out.push({ code: 'missing', n: g.missing });
  if (g.newer) out.push({ code: 'newer', n: g.newer });
  if (g.unlinked?.length) out.push({ code: 'unlinked', n: g.unlinked.length, line: g.unlinked[0] });
  if (g.answer === false) out.push({ code: 'answer' });
  if (g.answer == null) out.push({ code: 'noanswer' });
  if (g.outside) out.push({ code: 'outside', n: g.outside });
  return out;
}

/** 지도의 이름 — 제목, 없으면 파일 이름 */
export const mapName = (map) => map?.title || (map?.path || '').split('/').pop().replace(/\.(md|markdown)$/i, '');
