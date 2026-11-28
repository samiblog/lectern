// 한 일 (D218)의 계산 — 화면(activity.js) 없이 돌아가는 것만: 기간, 날마다 묶기, 거르기.
// DOM·store 를 쓰지 않는다 (tools/rules_check.mjs 가 Node 에서 tools/edges/activity_cases.js 로 시험한다). 날짜는 이 컴퓨터의 시각.

export const pad = (n) => String(n).padStart(2, '0');
export const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
export const shift = (d, days) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + days);
export const dayKey = (ms) => iso(new Date(ms));
export const clock = (ms) => { const d = new Date(ms); return `${pad(d.getHours())}:${pad(d.getMinutes())}`; };
/** 그 주의 월요일 */
export const monday = (d) => shift(d, -((d.getDay() + 6) % 7));
export const isDoc = (path) => /\.(md|markdown|html?|pdf)$/i.test(path);

/**
 * 기간 이름 → [시작, 끝] 'YYYY-MM-DD' (끝 포함). week: 이번 주 월요일~오늘, lastweek: 지난 주 월~일, month: 1일~오늘, day: 고른 날
 * @param {string} preset
 * @param {string} [day]
 * @param {Date} [now]
 */
export function rangeOf(preset, day = '', now = new Date()) {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  if (preset === 'day' && day) return [day, day];
  if (preset === 'today') return [iso(today), iso(today)];
  if (preset === 'yesterday') { const y = shift(today, -1); return [iso(y), iso(y)]; }
  if (preset === 'lastweek') { const m = shift(monday(today), -7); return [iso(m), iso(shift(m, 6))]; }
  if (preset === 'month') return [iso(new Date(today.getFullYear(), today.getMonth(), 1)), iso(today)];
  return [iso(monday(today)), iso(today)];
}

/** 요청 글의 첫 줄 (80자까지) */
export const firstLine = (text) => (text || '').split('\n').map((x) => x.trim()).find(Boolean)?.slice(0, 80) || '';

// Lectern 의 요청 글은 앞이 같다 ('Lectern 작성 안내(경로)의 … 절을 읽고,') — 세션 제목이 없을 때(claude -p 등) 첫 요청으로 제목을 지으면 모두 같아 보였다 (실제 Claude 시나리오가 찾음)
const BOILER = [
  /^Lectern[^()]{0,20}\([^)]*\)[^,]{0,40}?(?:읽고|따라)\s*,?\s*/,   // 'Lectern 작성 안내(경로)의 '…' 절을 읽고,' · '…를 따라' · ' 4장의 '…'을 읽고,'
  /^(?:Read|Following)\b[^()]{0,60}Lectern's[^()]{0,30}\([^)]*\)(?:\s*and)?,?\s*/i,
  /^아래는 Lectern 의 '한 일' 기록입니다\s*—?\s*/,
];

/** 세션의 제목으로 쓸 요청 글의 첫 줄 — Lectern 요청 글의 같은 앞부분과 긴 경로는 떼고 (80자까지) */
export function promptTitle(text) {
  let line = (text || '').split('\n').map((x) => x.trim()).find(Boolean) || '';
  for (const re of BOILER) line = line.replace(re, '');
  line = line.replace(/\((?:[A-Za-z]:|\/)[^()]*\)/g, '').replace(/\s{2,}/g, ' ').trim();
  return line.slice(0, 80);
}

/**
 * 서버의 것(GET /api/activity)을 날마다 → 프로젝트마다 → 세션·파일로. 새 날이 앞.
 * - 세션은 그날의 요청·쓰기만. 쓰기는 파일마다 하나 — 그날 한 번이라도 만들었으면 만듦(create), 처음 쓴 차례로 (at 은 그날 마지막으로 쓴 시각).
 * - 파일 날짜: 만든 날은 만듦(복사해 온 것은 가져옴 — 고친 시각이 그 전의 것이라 고침으로는 싣지 않는다), 고친 날이 다르면 그날 고침.
 * - 그날 세션 아래에 보인 파일은 '그 밖에 바뀐 파일'에서 뺀다 (같은 프로젝트).
 * @returns {Array<{key: string, projects: Array<{p: any, sessions: any[], files: any[]}>}>}
 */
export function group(data) {
  const days = new Map();
  const at = (key, p) => {
    if (!days.has(key)) days.set(key, new Map());
    const box = days.get(key);
    if (!box.has(p.root)) box.set(p.root, { p, sessions: [], files: [] });
    return box.get(p.root);
  };
  for (const p of data?.projects || []) {
    if (p.error) continue;
    const written = new Set();   // 'day|path'
    for (const s of p.sessions || []) {
      const parts = new Map();
      const part = (key) => {
        if (!parts.has(key)) parts.set(key, { s, prompts: [], writes: new Map() });
        return parts.get(key);
      };
      for (const pr of s.prompts || []) part(dayKey(pr.at)).prompts.push(pr);
      for (const w of s.writes || []) {
        const key = dayKey(w.at);
        const ws = part(key).writes;
        const had = ws.get(w.path);
        ws.set(w.path, { path: w.path, first: had ? had.first : w.at, at: w.at, op: had?.op === 'create' ? 'create' : w.op, gone: w.gone, title: w.title });
        written.add(`${key}|${w.path}`);
      }
      for (const [key, v] of parts) {
        const times = [...v.prompts.map((x) => x.at), ...[...v.writes.values()].map((x) => x.at)];
        at(key, p).sessions.push({ ...v, writes: [...v.writes.values()].sort((a, b) => a.first - b.first), start: Math.min(...times), end: Math.max(...times) });
      }
    }
    for (const f of p.files || []) {
      const marks = [];
      if (f.made != null) marks.push([dayKey(f.made), f.copied ? 'copied' : 'made', f.made]);
      if (f.changed != null && !f.copied && (f.made == null || dayKey(f.changed) !== dayKey(f.made))) marks.push([dayKey(f.changed), 'changed', f.changed]);
      for (const [key, kind, when] of marks) {
        if (!written.has(`${key}|${f.path}`)) at(key, p).files.push({ ...f, kind, at: when });
      }
    }
  }
  return [...days.keys()].sort().reverse().map((key) => {
    const projects = [...days.get(key).values()];
    for (const x of projects) {
      x.sessions.sort((a, b) => a.start - b.start);
      x.files.sort((a, b) => a.at - b.at);
    }
    return { key, projects };
  });
}

/** 거르기 글 → 낱말이 모두 든 것만 맞히는 함수 (대소문자 없이). 빈 글이면 null */
export function matcher(text) {
  const words = String(text || '').toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return null;
  return (...fields) => {
    const hay = fields.filter(Boolean).join(' ').toLowerCase();
    return words.every((w) => hay.includes(w));
  };
}

/**
 * 거른 날들 — 맞은 세션·파일만 남긴다. 세션은 제목·프로젝트 이름·요청·쓴 파일(경로·제목) 가운데 하나라도 맞으면, 파일은 경로·제목·프로젝트 이름.
 * titleOf(p, path, given): 파일의 제목 (화면이 트리의 제목을 준다)
 */
export function filterDays(days, filter, titleOf = (p, path, given) => given || '') {
  const hit = matcher(filter);
  if (!hit) return days;
  return days.map(({ key, projects }) => ({ key, projects: projects.map((x) => ({
    p: x.p,
    sessions: x.sessions.filter((v) => hit(v.s.title, x.p.name, ...v.prompts.map((pr) => pr.text), ...v.writes.map((w) => `${w.path} ${titleOf(x.p, w.path, w.title)}`))),
    files: x.files.filter((f) => hit(f.path, titleOf(x.p, f.path, f.title), x.p.name)),
  })).filter((x) => x.sessions.length || x.files.length) })).filter((d) => d.projects.length);
}
