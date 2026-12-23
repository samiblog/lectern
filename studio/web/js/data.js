// 분석 공간의 계산 (S2) — 화면 없이 돌아가는 것만: 화면 낱말, 폼의 절, 객체 목록 거르기와 고르기, 할 일 메뉴 나누기, 명령 줄의 제안, 출력 기록.
// DOM·store 를 쓰지 않는다 (tools/rules_check.mjs 가 Node 에서 studio/tests/data_cases.js 로 시험한다). 글자는 부르는 쪽이 t() 로 넘긴다.

/**
 * 결과 md 를 문서에 넣을 꼴로 — 첫 줄의 '# 제목' 을 level 단계 제목으로 내리고 그 아래 제목들도 같이 (문서의 절 하나가 되게)
 * @param {string} md
 * @param {number} [level] 결과의 맨 위 제목이 될 단계 (2 = ##)
 */
export function demoteHeadings(md, level = 2) {
  const shift = Math.max(0, level - 1);
  let fence = '';
  return String(md ?? '').split('\n').map((line) => {
    const f = line.match(/^(```+|~~~+)/);
    if (f) {
      if (!fence) fence = f[1];
      else if (line.startsWith(fence)) fence = '';
      return line;
    }
    if (fence) return line;
    const h = line.match(/^(#{1,6})(\s.*)$/);
    return h ? `${'#'.repeat(Math.min(6, h[1].length + shift))}${h[2]}` : line;
  }).join('\n');
}

// ---- 화면 낱말과 폼 (옛 D252) --------------------------------------------------------------------------

/** 화면 낱말 — 이 화면이 그릴 줄 아는 것 (studio/engine.py 의 UI 와 같아야 한다 — studio/tests/test_engine.py 가 본다) */
export const V2_UI = {"blocks": ["md", "form", "list", "buttons"], "fields": ["text", "textarea", "number", "check", "select", "cards", "buttons", "project-file", "project-folder", "period"], "commands": ["open", "form", "run", "view", "docs", "ask", "object", "grid"], "features": ["suggest", "suffix", "more", "sections", "preview", "live", "notice", "objects", "multi", "verbs", "object-screen", "quickline", "row-fields", "preview-chart", "studio", "facts"], "icons": ["equation", "model", "note", "chart", "table", "other", "series", "group", "scenario"]};

/**
 * 폼의 칸을 절로 — 처음 나온 차례대로, 절마다 접지 않은 칸과 '더 보기'에 접은 칸(more)
 * @param {any[]} fields
 * @returns {{title: string, fields: any[], more: any[]}[]}
 */
export function groupSections(fields) {
  const out = [];
  const byTitle = new Map();
  for (const f of fields || []) {
    const title = typeof f.section === 'string' ? f.section : '';
    let s = byTitle.get(title);
    if (!s) {
      s = { title, fields: [], more: [] };
      byTitle.set(title, s);
      out.push(s);
    }
    (f.more ? s.more : s.fields).push(f);
  }
  return out;
}

/** 한 줄에 놓을 절인지 — 칸이 모두 row 다 (S7: 시리즈마다 축 · 모양 · 값) */
export const isRowSection = (s) => !s.more.length && s.fields.length > 0 && s.fields.every((f) => f.row === true);

/**
 * 절들을 그릴 덩어리로 — 이어진 한 줄 절은 한 표로 묶는다. head: 칸 이름을 보일 줄 (앞 줄과 칸 이름이 같으면 다시 적지 않는다)
 * @param {{title: string, fields: any[], more: any[]}[]} sections
 * @returns {({rows: {section: any, head: boolean}[]} | {section: any})[]}
 */
export function layoutSections(sections) {
  const out = [];
  let last = '';
  for (const section of sections) {
    if (!isRowSection(section)) { out.push({ section }); last = ''; continue; }
    const labels = JSON.stringify(section.fields.map((f) => f.label));
    const at = out.at(-1);
    const row = { section, head: labels !== last };
    if (at?.rows) at.rows.push(row);
    else out.push({ rows: [row] });
    last = labels;
  }
  return out;
}

/** 단추의 명령(data-do 의 JSON) — 객체가 아니면 null */
export function parseDo(text) {
  try {
    const v = JSON.parse(String(text ?? ''));
    return v && typeof v === 'object' && !Array.isArray(v) ? v : null;
  } catch {
    return null;
  }
}

/** equion 이 준 요청 글에 경로·이름을 채운다 ({path} · {name} · {names}) */
export function fillPrompt(template, vars) {
  return String(template ?? '').replace(/(equion )?\{(path|names?)\}/g, (_, cmd, k) => (cmd || '') + (cmd && k === 'path' ? shellPath(vars?.path) : String(vars?.[k] ?? '')));
}

/** 터미널에 그대로 붙일 수 있는 경로 — 빈칸이나 셸이 달리 읽는 글자가 있으면 따옴표로 (cmd · PowerShell · bash 모두) */
export const shellPath = (path) => { const s = String(path ?? ''); return /^[\p{L}\p{N}._/\\-]*$/u.test(s) ? s : `"${s}"`; };

/** 파일 경로들 → 그 폴더들 (위 폴더까지, 가나다 차례) */
export function foldersOf(paths) {
  const set = new Set();
  for (const p of paths || []) {
    const parts = String(p).replace(/\\/g, '/').split('/').slice(0, -1);
    for (let i = 1; i <= parts.length; i += 1) set.add(parts.slice(0, i).join('/'));
  }
  return [...set].filter(Boolean).sort((a, b) => a.localeCompare(b));
}

/** 파일이 받는 확장자인가 — accept 가 비면 모두 */
export function acceptsFile(path, accept) {
  if (!Array.isArray(accept) || !accept.length) return true;
  const low = String(path ?? '').toLowerCase();
  return accept.some((x) => low.endsWith(String(x).toLowerCase()));
}

// ---- 객체 목록 · 여럿 고르기 · 메뉴 · 명령 줄 (옛 D255) ----------------------------------------------------

/** 화면의 자리(hash)와 고른 이름들 — 이름마다 한 줄 (이름에는 빈칸이 있을 수 있어도 줄바꿈은 없다) */
export const joinNames = (names) => (names || []).join('\n');
export const splitNames = (hash) => String(hash ?? '').split('\n').map((s) => s.trim()).filter(Boolean);

/**
 * 객체 목록의 묶음을 거르기 칸의 말로 — 이름(보일 글)·설명에 그 말이 든 항목만, 비는 묶음은 뺀다. 말이 비면 그대로
 * @param {any[]} sections
 * @param {string} word 소문자
 */
export function filterSections(sections, word) {
  const all = sections || [];
  if (!word) return all;
  const has = (x) => [x.name, x.label, x.info].some((v) => String(v ?? '').toLowerCase().includes(word));
  return all.map((s) => ({ ...s, items: (s.items || []).filter(has) })).filter((s) => s.items.length);
}

/**
 * 이름이 곧 내용인 묶음 (S11) — 이름판으로 촘촘히 그리고, 만든 것(식·모형·그래프 …)보다 아래에 둔다. 변수는 몇백 개씩 되어 위에 두면 나머지를 모두 밀어낸다
 */
export const PLAIN = new Set(['series', 'result']);
export const orderSections = (sections) => [false, true].flatMap((plain) => (sections || []).filter((s) => PLAIN.has(s.kind) === plain));
export const byName = (items) => [...(items || [])].sort((a, b) => String(a.label || a.name).localeCompare(String(b.label || b.name), 'ko', { numeric: true, sensitivity: 'base' }));

/**
 * 이름판의 열 — 다섯 가운데 넷은 한 칸에 드는 만큼 많은 열로, 긴 이름은 칸 여럿을 쓴다
 * @param {number[]} widths 이름마다의 폭 (칸의 안쪽 여백까지)
 * @param {number} room 이름판의 폭
 * @param {number} least 한 칸의 최소 폭 — 누르기 쉽게
 * @returns {{cols: number, spans: number[]}}
 */
export function nameGrid(widths, room, least = 36) {
  for (let cols = Math.max(1, Math.floor(room / least)); cols > 1; cols -= 1) {
    const cell = room / cols;
    if (widths.filter((w) => w > cell).length <= widths.length / 5) return { cols, spans: widths.map((w) => Math.min(cols, Math.max(1, Math.ceil(w / cell)))) };
  }
  return { cols: 1, spans: widths.map(() => 1) };
}

/**
 * Shift+누르기 — 보이는 이름들에서 두 이름 사이를 모두, 앞서 누른 것이 첫째가 되게 (둘 가운데 하나가 보이지 않으면 누른 것 하나)
 * @param {string[]} shown 보이는 행의 차례
 * @param {string|null} from 앞서 누른 것
 * @param {string} to 누른 것
 */
export function rangeNames(shown, from, to) {
  const a = shown.indexOf(from ?? '');
  const b = shown.indexOf(to);
  if (a < 0 || b < 0) return [to];
  const list = shown.slice(Math.min(a, b), Math.max(a, b) + 1);
  return a > b ? list.reverse() : list;
}

/** 여러 이름 가운데 아직 있는 것만 (터미널이 지웠을 수 있다). sections 가 없으면 그대로 */
export function aliveNames(names, sections) {
  if (!Array.isArray(sections)) return names || [];
  const have = new Set(sections.flatMap((s) => (s.items || []).map((x) => x.name)));
  return (names || []).filter((n) => have.has(n));
}

/** 이름이 바뀐 것들 — equion 의 답의 data.renamed ([[옛, 새], …]). 꼴이 다른 것은 뺀다 */
export const renamedOf = (r) => (Array.isArray(r?.data?.renamed) ? r.data.renamed : []).filter((x) => Array.isArray(x) && x.length === 2 && x.every((n) => n && typeof n === 'string'));

/** 이름들에 바뀐 이름을 — 열어 둔 창과 고른 것이 따라가게. 식('dlog(CP)')이나 '모형:시나리오' 안의 이름도 */
export function renameIn(names, pairs) {
  const to = new Map(pairs);
  return names.map((n) => n.replace(/[\p{L}_][\p{L}\p{N}_]*/gu, (x) => to.get(x) ?? x));
}

/**
 * 할 일 메뉴를 나눈다 — equion 이 준 차례대로 갈래(group)마다, 메뉴가 room 줄을 넘으면 갈래마다 앞의 몇만 두고 나머지는 '더 보기' 로 (D248 의 열두 줄)
 * @param {any[]} items
 * @param {number} room 할 일이 쓸 수 있는 줄 수 ('더 보기' 한 줄 포함)
 * @returns {{main: any[][], more: any[][]}}
 */
export function splitVerbs(items, room) {
  const groups = [...new Set((items || []).map((x) => x.group || ''))].map((g) => items.filter((x) => (x.group || '') === g));
  if ((items || []).length <= room || !groups.length) return { main: groups, more: [] };
  const keep = groups.map(() => 0);
  for (let left = room - 1; left > 0;) {   // 갈래마다 고르게 — 한쪽이 짧으면 남은 자리를 다른 갈래가
    let moved = false;
    for (let i = 0; i < groups.length && left > 0; i += 1) if (keep[i] < groups[i].length) { keep[i] += 1; left -= 1; moved = true; }
    if (!moved) break;
  }
  return { main: groups.map((g, i) => g.slice(0, keep[i])).filter((g) => g.length), more: groups.map((g, i) => g.slice(keep[i])).filter((g) => g.length) };
}

/** 글의 from~to 를 text 로 바꾼 글과 커서 자리 (제안·흐린 글자를 받을 때) */
export function replaceRange(value, from, to, text) {
  const v = String(value ?? '');
  const a = Math.max(0, Math.min(from, v.length));
  const b = Math.max(a, Math.min(to, v.length));
  return { value: v.slice(0, a) + text + v.slice(b), cursor: a + text.length };
}

/**
 * 더 치는 동안의 흐린 글자 — 앞서 받은 제안이 지금 글을 그대로 잇고 있으면 남은 부분 (새 답이 올 때까지 깜빡이지 않게), 아니면 ''
 * @param {string} full 앞서 받은 글과 흐린 글자를 이은 것
 * @param {string} value 지금 글
 */
export const restGhost = (full, value) => (value && full.length > value.length && full.startsWith(value) ? full.slice(value.length) : '');

/**
 * 제안 목록을 저절로 펼칠지 — 치던 낱말이 있거나 고를 것이 몇 안 되는 자리(선택지·고를 값·분석…). 식 안의 빈자리처럼 시리즈가 모두 맞는 곳과
 * 친 그대로인 하나뿐이면 펼치지 않는다 (Ctrl+Space 로는 언제든)
 * @param {any} r complete 의 답
 */
export function wantsList(r) {
  const items = r?.items || [];
  if (!items.length || !String(r.text || '').trim()) return false;
  const typed = r.token?.text || '';
  if (typed) return !(items.length === 1 && items[0].insert === typed);
  return items.every((x) => ['choice', 'option', 'analysis', 'model', 'scenario', 'period'].includes(x.kind));
}

/** 설명서를 물을 이름 — 첫 낱말, 분석(an)이면 고른 분석. 빈 줄이면 '' (꼴 표) */
export function helpTopic(text) {
  const words = String(text ?? '').trim().replace(/^\?\s*/, '').split(/\s+/).filter(Boolean);
  if (/^[^\s=]+\s*=/.test(String(text ?? '').trim())) return 'genr';   // 이름 = 식
  return words[0] === 'an' && /^[a-z_]\w*$/i.test(words[1] || '') ? words[1] : words[0] || '';
}

// ---- 창과 출력 기록 (S2) ----------------------------------------------------------------------------

/** 고친 일의 결과를 그 객체의 창에 보일지 — 이름과 종류. 시리즈·풀이 결과·시나리오는 창을 열지 않는다 (기록의 한 줄로 충분하다) */
const NO_WINDOW = new Set(['series', 'result', 'solution', 'scenario']);
export function madeName(result, sections) {
  const name = result?.changed ? result.data?.name : '';
  if (typeof name !== 'string' || !name) return '';
  const item = (sections || []).flatMap((s) => (s.items || []).map((x) => ({ ...x, sec: s.kind }))).find((x) => x.name === name);
  return item && !NO_WINDOW.has(item.kind) && !NO_WINDOW.has(item.sec) ? name : '';
}

/** 명령 줄의 결과를 창으로 볼 만한지 — 보기만 한 명령은 늘, 고친 일은 표나 그림이 있을 때 (한 문장이면 출력 기록으로 충분하다) */
export const worthWindow = (result) => !result?.changed || /^\s*\|.*\|\s*$|^\s*(```|~~~)/m.test(String(result?.md || ''));

/**
 * 출력 기록 — 파일에 남은 한 일(past, 새것 먼저)과 여기서 한 일(mine, 오래된 것 먼저)을 시간 차례로. 고친 일은 past 의 그 줄에 결과를 붙인다
 * (시각은 1초까지라 같은 명령의 가장 가까운 줄로 맞춘다). 파일의 기록에 없는 고친 일은 뺀다 — 되돌린 뒤 새 일을 해서 없던 일이 된 것이다 (S8).
 * past 를 아직 읽지 못했으면(null) 여기서 한 것을 그대로 둔다. 돌려주는 것은 오래된 것 먼저
 */
export function mergeLog(past, mine) {
  const rows = [...(past || [])].reverse().map((x) => ({ ...x, changed: true }));
  const used = new Set();
  const extra = [];
  for (const m of mine || []) {
    if (m.changed) {
      const at = Date.parse(m.at);
      let best = -1;
      rows.forEach((r, i) => { if (!used.has(i) && r.cmd === m.cmd && Math.abs(Date.parse(r.at) - at) < 120000 && (best < 0 || Math.abs(Date.parse(r.at) - at) <= Math.abs(Date.parse(rows[best].at) - at))) best = i; });
      if (best >= 0) { used.add(best); Object.assign(rows[best], { md: m.md, typed: m.typed }); continue; }
      if (past) continue;
    }
    extra.push(m);
  }
  const key = (x) => Math.floor(Date.parse(x.at) / 1000) || 0;
  return [...rows, ...extra].map((x, i) => ({ x, i })).sort((a, b) => key(a.x) - key(b.x) || a.i - b.i).map(({ x }) => x);
}

/** 되돌리기의 한 일을 가리키는 글 — 객체 목록의 undo·redo 와 기록의 줄이 같은 일인지 이것으로 본다 (S8) */
export const undoKey = (x) => (x ? `${x.at}\n${x.cmd}` : '');

/**
 * 하는 일의 진행 (S9 — GET /api/equion/progress 의 답) → 화면에 보일 것. head 는 무엇을 하는지(없으면 '' — 부르는 쪽이 '계산하는 중…'),
 * count 는 몇 가운데 몇 번째, share 는 0~1 (끝을 모르면 null), time 은 지난 초 (3초부터)
 * @param {any} p
 */
export function progressView(p) {
  if (p?.state !== 'running') return { waiting: p?.state === 'waiting', head: '', count: '', share: null, time: 0 };
  const { done, total } = p;
  const known = Number.isInteger(done) && Number.isInteger(total) && total > 0;
  return {
    waiting: false,
    head: String(p.text || ''),
    count: known ? `${done.toLocaleString('en-US')}/${total.toLocaleString('en-US')}` : Number.isInteger(done) ? done.toLocaleString('en-US') : '',
    share: known ? Math.min(1, done / total) : null,
    time: p.seconds >= 3 ? Math.floor(p.seconds) : 0,
  };
}

/** 파일을 고친 명령만 처음부터 차례대로 (틀린 줄·보기만 한 줄·되돌린 줄은 뺀다) */
export const scriptOf = (rows) => (rows || []).filter((x) => x.changed && !x.error && !x.undone && x.cmd).map((x) => x.cmd).join('\n');

// ---- 창을 나란히 (S12) ------------------------------------------------------------------

/** 모양마다 자리의 수 */
export const TILES = { cols: 2, rows: 2, four: 4 };

/**
 * 창 w 를 놓은 자리들 — 이미 보이면 그대로, 빈 자리가 있으면 거기, 없으면 지금 창(now)의 자리에. side: 지금 창은 두고 그다음 자리에
 * @template W
 * @param {(W | null)[]} view @param {number} n @param {W} w @param {W | null} now
 * @returns {(W | null)[]}
 */
export function seat(view, n, w, now, side = false) {
  const out = Array.from({ length: n }, (_, i) => view[i] ?? null);
  if (out.includes(w)) return out;
  const at = now ? out.indexOf(now) : -1;
  const empty = out.indexOf(null);
  out[empty >= 0 ? empty : at < 0 ? 0 : side ? (at + 1) % n : at] = w;
  return out;
}

/**
 * 빈 자리를 안 보이는 창으로 채운다 — 모양을 바꿨거나 창을 닫은 뒤. 지금 창은 늘 들어 있다. from: 이 순번의 창부터 차례로
 * @template W
 * @param {(W | null)[]} view @param {number} n @param {W[]} wins @param {W | null} now
 * @returns {(W | null)[]}
 */
export function fillSeats(view, n, wins, now, from = 0) {
  const out = Array.from({ length: n }, (_, i) => (view[i] && wins.includes(/** @type {W} */ (view[i])) ? view[i] : null));
  if (now && wins.includes(now) && !out.includes(now)) out[Math.max(0, out.indexOf(null))] = now;
  const rest = wins.map((_, i) => wins[(Math.max(0, from) + i) % wins.length]).filter((w) => !out.includes(w));
  return out.map((w) => w ?? rest.shift() ?? null);
}
